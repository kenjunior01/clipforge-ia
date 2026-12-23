# ClipForge IA — Checkout Paysuite, webhook e entrega idempotente de planos/créditos
import logging
import secrets
import time
from datetime import timedelta
from typing import Any, Dict, Optional, Tuple

from sqlalchemy.orm import Session

from catalog import (
    CREDIT_PACKAGE_CATALOG,
    PLAN_CATALOG,
    PURCHASABLE_METHODS,
    SUBSCRIPTION_DURATION_DAYS,
)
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


class PaymentsUnavailableError(RuntimeError):
    """Paysuite sem token configurado."""


def generate_reference(prefix: str, user_id: int) -> str:
    """Referência ASCII alfanumérica (<= 50 caracteres), como exige a Paysuite."""
    return f"{prefix}{user_id}{int(time.time())}{secrets.token_hex(4).upper()}"[:50]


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
) -> Payment:
    """Cria um pagamento pendente e uma solicitação de pagamento na Paysuite.

    O valor é sempre derivado do catálogo no servidor — nunca do cliente.
    """
    if method not in PURCHASABLE_METHODS:
        raise ValueError("Método de pagamento inválido. Use mpesa ou emola.")
    if not paysuite.is_configured():
        raise PaymentsUnavailableError(
            "Pagamentos indisponíveis: PAYSUITE_API_TOKEN não configurado."
        )

    if purpose == PaymentPurpose.SUBSCRIPTION:
        if plan is None:
            raise ValueError("Informe o plano da assinatura.")
        plan_info = PLAN_CATALOG.get(plan)
        if plan_info is None or plan == Plan.FREE:
            raise ValueError("Plano inválido para compra.")
        amount_mzn = float(plan_info["price_mzn"])
        description = (
            f"Assinatura {plan_info['name']} ({SUBSCRIPTION_DURATION_DAYS} dias)"
        )
        credit_package = None
    elif purpose == PaymentPurpose.CREDITS:
        if credit_package is None:
            raise ValueError("Informe o pacote de créditos.")
        package_info = CREDIT_PACKAGE_CATALOG.get(credit_package)
        if package_info is None:
            raise ValueError("Pacote de créditos inválido.")
        amount_mzn = float(package_info["price_mzn"])
        description = f"Compra de créditos: {package_info['name']}"
        plan = None
    else:  # pragma: no cover - enum fechado
        raise ValueError("Tipo de pagamento inválido.")

    prefix = "CFS" if purpose == PaymentPurpose.SUBSCRIPTION else "CFC"
    reference = generate_reference(prefix, user.id)

    payment = Payment(
        user_id=user.id,
        purpose=purpose,
        plan=plan,
        credit_package=credit_package,
        amount_mzn=amount_mzn,
        currency="MZN",
        method=method,
        phone=user.phone,
        reference=reference,
        status=PaymentStatus.PENDING,
        description=description,
    )
    db.add(payment)
    db.commit()
    db.refresh(payment)

    try:
        provider_data = paysuite.create_payment(
            amount_mzn=amount_mzn,
            reference=reference,
            method=method,
            description=description,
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
        "Checkout criado ref=%s user=%s purpose=%s amount=%.2f",
        reference,
        user.id,
        purpose.value,
        amount_mzn,
    )
    return payment


def _amount_matches(paid_amount: Any, expected: float) -> bool:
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
) -> Tuple[bool, str]:
    """Entrega o plano/créditos de um pagamento confirmado. Idempotente."""
    payment = (
        db.query(Payment).filter(Payment.id == payment_id).with_for_update().first()
    )
    if payment is None:
        return False, "payment_not_found"
    if payment.fulfilled_at is not None:
        return True, "already_fulfilled"

    if paid_amount is None or not _amount_matches(paid_amount, payment.amount_mzn):
        logger.error(
            "Valor divergente ref=%s esperado=%.2f recebido=%s source=%s",
            payment.reference,
            payment.amount_mzn,
            paid_amount,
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
    if provider_payment_id and not payment.paysuite_payment_id:
        payment.paysuite_payment_id = str(provider_payment_id)
    db.commit()
    logger.info(
        "Pagamento entregue ref=%s purpose=%s source=%s",
        payment.reference,
        payment.purpose.value,
        source,
    )
    return True, "fulfilled"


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
        )
        return reason, 200

    if event_name in {"payment.failed", "payment.cancelled", "payment.expired"}:
        mark_payment_failed(db, payment.id, reason=event_name)
        return "marked_failed", 200

    return "ignored_event", 200


def sync_payment(db: Session, payment: Payment) -> Payment:
    """Consulta a Paysuite e atualiza o pagamento local (usado ao consultar status)."""
    if payment.status == PaymentStatus.COMPLETED and payment.fulfilled_at is not None:
        return payment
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
            provider_payment_id=str(provider_data.get("id") or "")
            or payment.paysuite_payment_id,
            source="sync",
        )
    elif provider_status in PROVIDER_FAILURE_STATUSES:
        mark_payment_failed(db, payment.id, reason=f"provider:{provider_status}")

    db.refresh(payment)
    return payment
