# ClipForge IA — Checkout (Paysuite / PayPal / link Paysuite), webhooks e entrega idempotente
import logging
import secrets
import time
from datetime import timedelta
from typing import Any, Dict, Optional, Tuple

from sqlalchemy.orm import Session

from catalog import (
    CREDIT_PACKAGE_CATALOG,
    PAYPAL_METHOD,
    PAYSUITE_LINK_METHOD,
    PAYSUITE_METHODS,
    PLAN_CATALOG,
    PURCHASABLE_METHODS,
    SUBSCRIPTION_DURATION_DAYS,
    find_hosted_link,
)
from config import settings
from credits_model import CreditPackage, CreditTransactionType
from credits_service import add_credits
from models import (
    Payment,
    PaymentPurpose,
    PaymentStatus,
    Plan,
    Subscription,
    User,
    utcnow,
)
from payments import PaysuiteError, paysuite
from paypal import PayPalError, extract_completed_capture, paypal

logger = logging.getLogger("clipforge.payments")

PROVIDER_SUCCESS_STATUSES = {"completed", "complete", "success", "successful", "paid"}
PROVIDER_FAILURE_STATUSES = {
    "failed",
    "failure",
    "cancelled",
    "canceled",
    "expired",
    "rejected",
}
PAYPAL_ORDER_FAILURE_STATUSES = {"VOIDED", "DECLINED", "EXPIRED"}
PAYPAL_CAPTURE_SUCCESS_EVENTS = {"PAYMENT.CAPTURE.COMPLETED"}
PAYPAL_CAPTURE_FAILURE_EVENTS = {
    "PAYMENT.CAPTURE.DENIED",
    "PAYMENT.CAPTURE.DECLINED",
    "CHECKOUT.ORDER.VOIDED",
}


class PaymentsUnavailableError(RuntimeError):
    """Provider de pagamento sem credenciais configuradas."""


def generate_reference(prefix: str, user_id: int) -> str:
    """Referência ASCII alfanumérica (<= 50 caracteres), como exige a Paysuite."""
    return f"{prefix}{user_id}{int(time.time())}{secrets.token_hex(4).upper()}"[:50]


def _target_details(
    purpose: PaymentPurpose,
    plan: Optional[Plan],
    credit_package: Optional[CreditPackage],
) -> Dict[str, Any]:
    """Resolve preço e descrição de um item usando apenas o catálogo do servidor."""
    if purpose == PaymentPurpose.SUBSCRIPTION:
        if plan is None:
            raise ValueError("Informe o plano da assinatura.")
        plan_info = PLAN_CATALOG.get(plan)
        if plan_info is None or plan == Plan.FREE:
            raise ValueError("Plano inválido para compra.")
        return {
            "purpose": purpose,
            "plan": plan,
            "credit_package": None,
            "key": plan.value,
            "amount_mzn": float(plan_info["price_mzn"]),
            "amount_usd": float(plan_info.get("price_usd") or 0),
            "description": f"Assinatura {plan_info['name']} ({SUBSCRIPTION_DURATION_DAYS} dias)",
        }
    if purpose == PaymentPurpose.CREDITS:
        if credit_package is None:
            raise ValueError("Informe o pacote de créditos.")
        package_info = CREDIT_PACKAGE_CATALOG.get(credit_package)
        if package_info is None:
            raise ValueError("Pacote de créditos inválido.")
        return {
            "purpose": purpose,
            "plan": None,
            "credit_package": credit_package,
            "key": credit_package.value,
            "amount_mzn": float(package_info["price_mzn"]),
            "amount_usd": float(package_info.get("price_usd") or 0),
            "description": f"Compra de créditos: {package_info['name']}",
        }
    raise ValueError("Tipo de pagamento inválido.")  # pragma: no cover - enum fechado


def _reference_prefix(details: Dict[str, Any], provider_prefix: str) -> str:
    kind = "S" if details["purpose"] == PaymentPurpose.SUBSCRIPTION else "C"
    return f"{provider_prefix}{kind}" if provider_prefix else f"CF{kind}"


def create_checkout(
    db: Session,
    user: User,
    *,
    purpose: PaymentPurpose,
    method: str,
    plan: Optional[Plan] = None,
    credit_package: Optional[CreditPackage] = None,
    return_url: Optional[str] = None,
    webhook_url: Optional[str] = None,
    cancel_url: Optional[str] = None,
) -> Payment:
    """Cria um pagamento pendente e inicia o checkout no provider escolhido.

    O valor é sempre derivado do catálogo no servidor — nunca do cliente.
    """
    if method not in PURCHASABLE_METHODS:
        raise ValueError("Método de pagamento inválido.")
    if method == PAYPAL_METHOD and purpose != PaymentPurpose.SUBSCRIPTION:
        raise ValueError(
            "O PayPal está disponível apenas para pagamentos de subscrição."
        )
    details = _target_details(purpose, plan, credit_package)

    if method == PAYPAL_METHOD:
        return _create_paypal_checkout(
            db, user, details, return_url=return_url, cancel_url=cancel_url
        )
    if method == PAYSUITE_LINK_METHOD:
        return _create_link_checkout(db, user, details, method=method, missing_ok=False)
    if paysuite.is_configured():
        return _create_paysuite_checkout(
            db,
            user,
            details,
            method=method,
            return_url=return_url,
            webhook_url=webhook_url,
        )
    # Sem token da API da Paysuite: recorre ao link alojado do item, se existir.
    link_payment = _create_link_checkout(db, user, details, method=method, missing_ok=True)
    if link_payment is not None:
        return link_payment
    raise PaymentsUnavailableError(
        "Pagamentos indisponíveis: PAYSUITE_API_TOKEN não configurado."
    )


def _new_pending_payment(
    db: Session, user: User, details: Dict[str, Any], **fields: Any
) -> Payment:
    payment = Payment(
        user_id=user.id,
        purpose=details["purpose"],
        plan=details["plan"],
        credit_package=details["credit_package"],
        amount_mzn=details["amount_mzn"],
        phone=user.phone,
        status=PaymentStatus.PENDING,
        description=details["description"],
        **fields,
    )
    db.add(payment)
    db.commit()
    db.refresh(payment)
    return payment


def _create_paysuite_checkout(
    db: Session,
    user: User,
    details: Dict[str, Any],
    *,
    method: str,
    return_url: Optional[str],
    webhook_url: Optional[str],
) -> Payment:
    reference = generate_reference(_reference_prefix(details, "CF"), user.id)
    payment = _new_pending_payment(
        db,
        user,
        details,
        currency="MZN",
        provider="paysuite",
        method=method,
        reference=reference,
    )
    try:
        provider_data = paysuite.create_payment(
            amount_mzn=details["amount_mzn"],
            reference=reference,
            method=method,
            description=details["description"],
            return_url=return_url,
            webhook_url=webhook_url,
        )
    except PaysuiteError as exc:
        logger.warning("Falha ao criar pagamento %s na Paysuite: %s", reference, exc)
        payment.status = PaymentStatus.FAILED
        payment.completed_at = utcnow()
        db.commit()
        raise

    checkout_url = provider_data.get("checkout_url")
    if not checkout_url:
        payment.status = PaymentStatus.FAILED
        payment.completed_at = utcnow()
        db.commit()
        raise PaysuiteError("Paysuite não retornou checkout_url")

    payment.paysuite_payment_id = provider_data.get("id")
    payment.checkout_url = checkout_url
    db.commit()
    db.refresh(payment)
    logger.info(
        "Checkout Paysuite criado ref=%s user=%s purpose=%s amount=%.2f",
        reference,
        user.id,
        details["purpose"].value,
        details["amount_mzn"],
    )
    return payment


def _create_link_checkout(
    db: Session,
    user: User,
    details: Dict[str, Any],
    *,
    method: str,
    missing_ok: bool,
) -> Optional[Payment]:
    """Regista um pagamento pendente associado ao link Paysuite alojado do item.

    O link tem valor fixo definido no painel da Paysuite, por isso só é usado
    quando existe uma entrada indexada pelo id do plano/pacote.
    """
    link = find_hosted_link(
        settings.paysuite_payment_links, key=details["key"], method=method
    )
    if not link:
        if missing_ok:
            return None
        raise ValueError("Não há link de pagamento Paysuite configurado para este item.")
    reference = generate_reference(_reference_prefix(details, "CF"), user.id)
    payment = _new_pending_payment(
        db,
        user,
        details,
        currency="MZN",
        provider="paysuite",
        method=PAYSUITE_LINK_METHOD,
        reference=reference,
        checkout_url=link,
    )
    logger.info(
        "Checkout por link Paysuite criado ref=%s user=%s item=%s",
        reference,
        user.id,
        details["key"],
    )
    return payment


def _create_paypal_checkout(
    db: Session,
    user: User,
    details: Dict[str, Any],
    *,
    return_url: Optional[str],
    cancel_url: Optional[str],
) -> Payment:
    if not paypal.is_configured():
        raise PaymentsUnavailableError(
            "Pagamentos indisponíveis: PAYPAL_CLIENT_ID/PAYPAL_CLIENT_SECRET não configurados."
        )
    amount_usd = round(float(details["amount_usd"]), 2)
    if amount_usd <= 0:
        raise ValueError("Este item não tem preço em USD definido para PayPal.")
    reference = generate_reference(_reference_prefix(details, "PP"), user.id)
    payment = _new_pending_payment(
        db,
        user,
        details,
        amount_charged=amount_usd,
        currency="USD",
        provider="paypal",
        method=PAYPAL_METHOD,
        reference=reference,
    )
    try:
        order = paypal.create_order(
            amount=amount_usd,
            currency="USD",
            reference=reference,
            description=details["description"],
            return_url=return_url,
            cancel_url=cancel_url,
        )
    except PayPalError as exc:
        logger.warning("Falha ao criar pedido PayPal %s: %s", reference, exc)
        payment.status = PaymentStatus.FAILED
        payment.completed_at = utcnow()
        db.commit()
        raise

    approve_url = order.get("approve_url")
    order_id = order.get("id")
    if not approve_url or not order_id:
        payment.status = PaymentStatus.FAILED
        payment.completed_at = utcnow()
        db.commit()
        raise PayPalError("PayPal não retornou o link de aprovação")

    payment.provider_payment_id = str(order_id)
    payment.checkout_url = str(approve_url)
    db.commit()
    db.refresh(payment)
    logger.info(
        "Checkout PayPal criado ref=%s user=%s purpose=%s amount=%.2f USD",
        reference,
        user.id,
        details["purpose"].value,
        amount_usd,
    )
    return payment


# ---------------------------------------------------------------------------
# Entrega idempotente
# ---------------------------------------------------------------------------
def _expected_charge(payment: Payment) -> Tuple[float, str]:
    """Valor e moeda que o provider deve ter cobrado para este pagamento."""
    currency = (payment.currency or "MZN").upper()
    if currency != "MZN" and payment.amount_charged is not None:
        return float(payment.amount_charged), currency
    return float(payment.amount_mzn), "MZN"


def _amount_matches(
    paid_amount: Any,
    expected: float,
    paid_currency: Optional[str] = None,
    expected_currency: Optional[str] = None,
) -> bool:
    if paid_currency and expected_currency:
        if str(paid_currency).strip().upper() != str(expected_currency).strip().upper():
            return False
    try:
        paid = float(paid_amount)
    except (TypeError, ValueError):
        return False
    return abs(paid - float(expected)) <= 0.01


def fulfill_payment(
    db: Session,
    payment_id: int,
    *,
    paid_amount: Optional[float],
    provider_payment_id: Optional[str] = None,
    source: str = "webhook",
    paid_currency: Optional[str] = None,
) -> Tuple[bool, str]:
    """Entrega o plano/créditos de um pagamento confirmado. Idempotente."""
    payment = (
        db.query(Payment).filter(Payment.id == payment_id).with_for_update().first()
    )
    if payment is None:
        return False, "payment_not_found"
    if payment.fulfilled_at is not None:
        return True, "already_fulfilled"

    expected_amount, expected_currency = _expected_charge(payment)
    if paid_amount is None or not _amount_matches(
        paid_amount, expected_amount, paid_currency, expected_currency
    ):
        logger.error(
            "Valor divergente ref=%s esperado=%.2f %s recebido=%s %s source=%s",
            payment.reference,
            expected_amount,
            expected_currency,
            paid_amount,
            paid_currency or "",
            source,
        )
        return False, "amount_mismatch"

    now = utcnow()

    if payment.purpose == PaymentPurpose.SUBSCRIPTION:
        if payment.plan is None or payment.plan == Plan.FREE:
            return False, "missing_plan"
        user = db.query(User).filter(User.id == payment.user_id).with_for_update().first()
        if user is None:
            return False, "user_not_found"

        db.query(Subscription).filter(
            Subscription.user_id == user.id, Subscription.status == "active"
        ).update({"status": "expired"}, synchronize_session=False)

        plan_info = PLAN_CATALOG[payment.plan]
        db.add(
            Subscription(
                user_id=user.id,
                plan=payment.plan,
                price_mzn=payment.amount_mzn,
                status="active",
                started_at=now,
                expires_at=now + timedelta(days=SUBSCRIPTION_DURATION_DAYS),
                auto_renew=False,
            )
        )
        user.plan = payment.plan
        user.videos_used_this_month = 0
        user.month_started_at = now

        monthly_credits = int(plan_info["monthly_credits"])
        if monthly_credits > 0:
            add_credits(
                db,
                user.id,
                monthly_credits,
                description=f"Créditos do plano {plan_info['name']}",
                reference_id=payment.reference,
                transaction_type=CreditTransactionType.BONUS,
                commit=False,
            )
    elif payment.purpose == PaymentPurpose.CREDITS:
        if payment.credit_package is None:
            return False, "missing_package"
        package_info = CREDIT_PACKAGE_CATALOG.get(payment.credit_package)
        if package_info is None:
            return False, "missing_package"
        add_credits(
            db,
            payment.user_id,
            int(package_info["credits"]),
            description=f"Compra de créditos: {package_info['name']}",
            reference_id=payment.reference,
            transaction_type=CreditTransactionType.PURCHASE,
            commit=False,
        )
    else:  # pragma: no cover
        return False, "invalid_purpose"

    payment.status = PaymentStatus.COMPLETED
    payment.completed_at = now
    payment.fulfilled_at = now
    if (
        provider_payment_id
        and payment.provider == "paysuite"
        and not payment.paysuite_payment_id
    ):
        payment.paysuite_payment_id = str(provider_payment_id)
    db.commit()
    logger.info(
        "Pagamento entregue ref=%s purpose=%s source=%s",
        payment.reference,
        payment.purpose.value,
        source,
    )
    return True, "fulfilled"


def confirm_payment(db: Session, payment: Payment) -> Tuple[bool, str]:
    """Confirma manualmente um pagamento pendente (operador com chave interna).

    Usado para pagamentos por link alojado, em que não há confirmação automática.
    """
    expected_amount, _currency = _expected_charge(payment)
    return fulfill_payment(
        db, payment.id, paid_amount=expected_amount, source="manual_confirm"
    )


def mark_payment_failed(db: Session, payment_id: int, *, reason: str) -> bool:
    payment = (
        db.query(Payment).filter(Payment.id == payment_id).with_for_update().first()
    )
    if payment is None or payment.fulfilled_at is not None:
        return False
    if payment.status != PaymentStatus.PENDING:
        return False
    payment.status = PaymentStatus.FAILED
    payment.completed_at = utcnow()
    db.commit()
    logger.info("Pagamento %s marcado como falho (%s)", payment.reference, reason)
    return True


# ---------------------------------------------------------------------------
# Webhooks
# ---------------------------------------------------------------------------
def handle_webhook_event(db: Session, event: Dict[str, Any]) -> Tuple[str, int]:
    """Processa um evento assinado da Paysuite. Retorna (mensagem, http_status)."""
    event_name = str(event.get("event") or event.get("type") or "").strip().lower()
    data = event.get("data") if isinstance(event.get("data"), dict) else {}
    reference = data.get("reference")
    provider_id = data.get("id")

    payment = None
    if reference:
        payment = db.query(Payment).filter(Payment.reference == str(reference)).first()
    if payment is None and provider_id:
        payment = (
            db.query(Payment)
            .filter(Payment.paysuite_payment_id == str(provider_id))
            .first()
        )
    if payment is None:
        logger.warning("Webhook Paysuite com referência desconhecida: %s", reference)
        return "ignored_unknown_reference", 200

    if (
        provider_id
        and payment.paysuite_payment_id
        and str(provider_id) != str(payment.paysuite_payment_id)
    ):
        logger.error(
            "Webhook com id de pagamento divergente ref=%s", payment.reference
        )
        return "ignored_payment_id_mismatch", 200

    if event_name in {"payment.success", "payment.completed", "payment_success"}:
        ok, reason = fulfill_payment(
            db,
            payment.id,
            paid_amount=data.get("amount"),
            provider_payment_id=str(provider_id) if provider_id else None,
            source="webhook",
            paid_currency=data.get("currency"),
        )
        return reason, 200

    if event_name in {"payment.failed", "payment.cancelled", "payment.expired"}:
        mark_payment_failed(db, payment.id, reason=event_name)
        return "marked_failed", 200

    return "ignored_event", 200


def _find_paypal_payment(
    db: Session, *, reference: Optional[str], order_id: Optional[str]
) -> Optional[Payment]:
    payment = None
    if reference:
        payment = db.query(Payment).filter(Payment.reference == str(reference)).first()
    if payment is None and order_id:
        payment = (
            db.query(Payment)
            .filter(Payment.provider_payment_id == str(order_id))
            .first()
        )
    return payment


def handle_paypal_webhook_event(db: Session, event: Dict[str, Any]) -> Tuple[str, int]:
    """Processa um evento do PayPal já verificado. Retorna (mensagem, http_status)."""
    event_type = str(event.get("event_type") or "").strip().upper()
    resource = event.get("resource") if isinstance(event.get("resource"), dict) else {}
    if event_type not in PAYPAL_CAPTURE_SUCCESS_EVENTS | PAYPAL_CAPTURE_FAILURE_EVENTS:
        return "ignored_event", 200

    reference = resource.get("custom_id") or resource.get("invoice_id")
    order_id = None
    supplementary = resource.get("supplementary_data")
    if isinstance(supplementary, dict):
        related = supplementary.get("related_ids")
        if isinstance(related, dict):
            order_id = related.get("order_id")

    payment = _find_paypal_payment(db, reference=reference, order_id=order_id)
    if payment is None:
        logger.warning("Webhook PayPal com referência desconhecida: %s", reference)
        return "ignored_unknown_reference", 200
    if payment.provider != "paypal":
        return "ignored_provider_mismatch", 200
    if (
        order_id
        and payment.provider_payment_id
        and str(order_id) != str(payment.provider_payment_id)
    ):
        logger.error("Webhook PayPal com order id divergente ref=%s", payment.reference)
        return "ignored_payment_id_mismatch", 200

    if event_type in PAYPAL_CAPTURE_SUCCESS_EVENTS:
        amount = resource.get("amount") if isinstance(resource.get("amount"), dict) else {}
        if str(resource.get("status") or "COMPLETED").upper() != "COMPLETED":
            return "ignored_status", 200
        ok, reason = fulfill_payment(
            db,
            payment.id,
            paid_amount=amount.get("value"),
            paid_currency=amount.get("currency_code"),
            provider_payment_id=str(order_id) if order_id else None,
            source="paypal_webhook",
        )
        return reason, 200

    mark_payment_failed(db, payment.id, reason=event_type.lower())
    return "marked_failed", 200


# ---------------------------------------------------------------------------
# Sincronização
# ---------------------------------------------------------------------------
def _sync_paysuite_payment(db: Session, payment: Payment) -> Payment:
    if not payment.paysuite_payment_id or not paysuite.is_configured():
        return payment
    try:
        provider_data = paysuite.get_payment(payment.paysuite_payment_id)
    except PaysuiteError as exc:
        logger.warning(
            "Falha ao consultar pagamento %s na Paysuite: %s", payment.reference, exc
        )
        return payment

    provider_status = str(provider_data.get("status") or "").strip().lower()
    if provider_status in PROVIDER_SUCCESS_STATUSES:
        fulfill_payment(
            db,
            payment.id,
            paid_amount=provider_data.get("amount", payment.amount_mzn),
            paid_currency=provider_data.get("currency"),
            provider_payment_id=str(provider_data.get("id") or "")
            or payment.paysuite_payment_id,
            source="sync",
        )
    elif provider_status in PROVIDER_FAILURE_STATUSES:
        mark_payment_failed(db, payment.id, reason=f"provider:{provider_status}")

    db.refresh(payment)
    return payment


def _sync_paypal_payment(db: Session, payment: Payment) -> Payment:
    if not payment.provider_payment_id or not paypal.is_configured():
        return payment
    try:
        order = paypal.get_order(payment.provider_payment_id)
        status = str(order.get("status") or "").upper()
        if status == "APPROVED":
            order = paypal.capture_order(
                payment.provider_payment_id, request_id=f"capture-{payment.reference}"
            )
            status = str(order.get("status") or "").upper()
    except PayPalError as exc:
        logger.warning(
            "Falha ao sincronizar pagamento %s no PayPal: %s", payment.reference, exc
        )
        return payment

    if status == "COMPLETED":
        capture = extract_completed_capture(order)
        if capture:
            fulfill_payment(
                db,
                payment.id,
                paid_amount=capture.get("value"),
                paid_currency=capture.get("currency"),
                provider_payment_id=payment.provider_payment_id,
                source="paypal_sync",
            )
    elif status in PAYPAL_ORDER_FAILURE_STATUSES:
        mark_payment_failed(db, payment.id, reason=f"paypal:{status.lower()}")

    db.refresh(payment)
    return payment


def sync_payment(db: Session, payment: Payment) -> Payment:
    """Consulta o provider e atualiza o pagamento local (usado ao consultar status)."""
    if payment.status == PaymentStatus.COMPLETED and payment.fulfilled_at is not None:
        return payment
    if payment.provider == PAYPAL_METHOD:
        return _sync_paypal_payment(db, payment)
    return _sync_paysuite_payment(db, payment)
