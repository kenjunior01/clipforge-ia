# ClipForge IA — Backend SaaS (FastAPI)
import hmac
import json
import logging
from html import escape
from typing import List, Optional

from fastapi import Depends, FastAPI, File, Header, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import ai as ai_service
import batch
import credits_schema
import credits_service
import frontend
import materials as materials_service
import payments_service
import schemas
import script_templates
import tasks as task_service
from auth import (
    create_access_token,
    get_current_user,
    get_password_hash,
    verify_password,
)
from batch import BatchProcessResponse, process_csv_batch
from catalog import (
    CREDIT_PACKAGE_CATALOG,
    PAYSUITE_METHODS,
    PLAN_CATALOG,
    PUBLIC_PAYMENT_METHODS,
    WELCOME_BONUS_CREDITS,
)
from config import settings
from credits_model import CreditTransactionType, UserCredit
from database import get_db, init_db
from models import (
    Payment,
    PaymentPurpose,
    PaymentStatus,
    Plan,
    User,
    utcnow,
)
from payments import PaysuiteError, paysuite
from payments_service import PaymentsUnavailableError
from paypal import PayPalError, paypal

logger = logging.getLogger("clipforge.api")

try:
    init_db()
except Exception:  # pragma: no cover - banco indisponível no cold start
    logger.exception("Falha ao inicializar o schema do banco no startup")

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "ClipForge IA — estúdio de vídeo com IA: geração de roteiros, recursos visuais "
        "gratuitos e assinaturas internacionais com PayPal."
    ),
    # A documentação técnica da API não é exposta publicamente.
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
    openapi_tags=[
        {"name": "auth", "description": "Cadastro, login e sessão"},
        {"name": "users", "description": "Estatísticas e vídeos do usuário"},
        {"name": "plans", "description": "Planos de assinatura"},
        {"name": "payments", "description": "Checkout e webhooks PayPal"},
        {"name": "credits", "description": "Créditos e histórico"},
        {"name": "videos", "description": "Tarefas de geração de vídeo"},
        {"name": "materials", "description": "Recursos visuais gratuitos"},
        {"name": "templates", "description": "Templates de roteiro"},
        {"name": "batch", "description": "Processamento em lote (CSV)"},
        {"name": "ai", "description": "Geração de roteiros com IA"},
        {"name": "internal", "description": "Endpoints internos do worker"},
    ],
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    # Sem X-Frame-Options: a app é mostrada dentro do preview da v0.
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return response


# =============================================================================
# Helpers
# =============================================================================
def _plans_catalog() -> List[schemas.PlanInfo]:
    return [
        schemas.PlanInfo(
            id=plan,
            name=info["name"],
            price_mzn=info["price_mzn"],
            price_usd=float(info.get("price_usd") or 0),
            videos_per_month=info["videos_per_month"],
            max_duration_seconds=info["max_duration_seconds"],
            monthly_credits=info["monthly_credits"],
            features=info["features"],
        )
        for plan, info in PLAN_CATALOG.items()
    ]


def _public_base_url(request: Request) -> str:
    configured = (settings.PUBLIC_BASE_URL or "").strip().rstrip("/")
    if configured:
        return configured
    return str(request.base_url).rstrip("/")


def _return_url(request: Request) -> str:
    frontend = (settings.FRONTEND_URL or "").strip().rstrip("/")
    base = frontend or _public_base_url(request)
    return f"{base}/pagamento/sucesso"


def _cancel_url(request: Request) -> str:
    frontend = (settings.FRONTEND_URL or "").strip().rstrip("/")
    base = frontend or _public_base_url(request)
    return f"{base}/?pagamento=cancelado"


def _webhook_url(request: Request) -> str:
    return f"{_public_base_url(request)}/webhook/paysuite"


def _checkout_response(payment: Payment) -> schemas.CheckoutResponse:
    return schemas.CheckoutResponse(
        payment_id=payment.id,
        reference=payment.reference,
        purpose=payment.purpose,
        plan=payment.plan,
        credit_package=payment.credit_package,
        amount_mzn=payment.amount_mzn,
        amount_charged=payment.amount_charged,
        currency=payment.currency,
        provider=payment.provider,
        method=payment.method,
        status=payment.status,
        checkout_url=payment.checkout_url,
        paysuite_payment_id=payment.paysuite_payment_id,
        provider_payment_id=payment.provider_payment_id,
        created_at=payment.created_at,
    )


def _run_checkout(
    db: Session,
    user: User,
    request: Request,
    *,
    purpose: PaymentPurpose,
    method: str,
    plan: Optional[Plan] = None,
    credit_package=None,
) -> schemas.CheckoutResponse:
    try:
        payment = payments_service.create_checkout(
            db,
            user,
            purpose=purpose,
            method=method,
            plan=plan,
            credit_package=credit_package,
            return_url=_return_url(request),
            webhook_url=_webhook_url(request),
            cancel_url=_cancel_url(request),
        )
    except PaymentsUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except (PaysuiteError, PayPalError) as exc:
        raise HTTPException(
            status_code=502, detail=f"Não foi possível iniciar o pagamento: {exc}"
        )
    return _checkout_response(payment)


def _get_owned_payment(db: Session, payment_id: int, user: User) -> Payment:
    payment = (
        db.query(Payment)
        .filter(Payment.id == payment_id, Payment.user_id == user.id)
        .first()
    )
    if not payment:
        raise HTTPException(status_code=404, detail="Pagamento não encontrado")
    return payment


# =============================================================================
# Health / Root
# =============================================================================
@app.get("/health", tags=["root"])
def health():
    ai_info = ai_service.provider_status()
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "paypal_configured": paypal.is_configured(),
        "ai_configured": ai_info["configured"],
        "ai_provider": ai_info["provider"],
        "nvidia_configured": ai_service.nvidia_client.is_configured(),
    }


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def root():
    return HTMLResponse(frontend.render_app_html())


# =============================================================================
# Auth
# =============================================================================
@app.post("/auth/register", response_model=schemas.UserResponse, tags=["auth"])
def register(user_in: schemas.UserCreate, db: Session = Depends(get_db)):
    email = user_in.email.strip().lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=400, detail="Email já cadastrado")
    try:
        password_hash = get_password_hash(user_in.password)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    user = User(
        email=email,
        password_hash=password_hash,
        full_name=user_in.full_name,
        phone=user_in.phone,
        plan=Plan.FREE,
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="Email já cadastrado")
    credits_service.add_credits(
        db,
        user.id,
        WELCOME_BONUS_CREDITS,
        description="Créditos de boas-vindas",
        transaction_type=CreditTransactionType.BONUS,
        commit=False,
    )
    db.commit()
    db.refresh(user)
    return user


@app.post("/auth/token", response_model=schemas.Token, tags=["auth"])
def login(user_in: schemas.UserLogin, db: Session = Depends(get_db)):
    email = user_in.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(user_in.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Credenciais inválidas")
    access_token = create_access_token(data={"user_id": user.id})
    return {"access_token": access_token, "token_type": "bearer"}


@app.get("/auth/me", response_model=schemas.UserResponse, tags=["auth"])
def me(current_user: User = Depends(get_current_user)):
    return current_user


# =============================================================================
# Usuário / Estatísticas
# =============================================================================
@app.get("/users/me/stats", response_model=schemas.UserStats, tags=["users"])
def user_stats(
    current_user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    return task_service.get_user_stats(db, current_user)


@app.get(
    "/users/me/videos", response_model=List[schemas.VideoTaskResponse], tags=["users"]
)
def list_videos(
    current_user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    return task_service.list_user_videos(db, current_user.id)


# =============================================================================
# Planos
# =============================================================================
@app.get("/plans", response_model=List[schemas.PlanInfo], tags=["plans"])
def list_plans():
    return _plans_catalog()


@app.post(
    "/users/me/subscribe", response_model=schemas.CheckoutResponse, tags=["payments"]
)
def subscribe(
    sub_in: schemas.SubscriptionCreate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Inicia a compra de um plano (o plano só é ativado após o pagamento)."""
    return _run_checkout(
        db,
        current_user,
        request,
        purpose=PaymentPurpose.SUBSCRIPTION,
        method=sub_in.method,
        plan=sub_in.plan,
    )


# =============================================================================
# Pagamentos (Paysuite — M-Pesa / eMola)
# =============================================================================
@app.get(
    "/payments/options", response_model=schemas.PaymentOptionsResponse, tags=["payments"]
)
def payment_options():
    """Catálogo público de planos e métodos de pagamento disponíveis na plataforma."""
    return schemas.PaymentOptionsResponse(
        paysuite_configured=paysuite.is_configured(),
        paypal_configured=paypal.is_configured(),
        methods=list(PUBLIC_PAYMENT_METHODS),
        plans=_plans_catalog(),
        credit_packages=credits_schema.CREDIT_PACKAGES,
        payment_links={},
    )


@app.get(
    "/payments/me", response_model=List[schemas.PaymentResponse], tags=["payments"]
)
def list_my_payments(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    limit: int = 50,
):
    safe_limit = max(1, min(limit, 100))
    return (
        db.query(Payment)
        .filter(Payment.user_id == current_user.id)
        .order_by(Payment.created_at.desc(), Payment.id.desc())
        .limit(safe_limit)
        .all()
    )


@app.post(
    "/payments/checkout", response_model=schemas.CheckoutResponse, tags=["payments"]
)
def create_checkout(
    checkout_in: schemas.CheckoutRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Cria um checkout Paysuite (M-Pesa ou e-Mola) para plano ou pacote de créditos."""
    return _run_checkout(
        db,
        current_user,
        request,
        purpose=checkout_in.purpose,
        method=checkout_in.method,
        plan=checkout_in.plan,
        credit_package=checkout_in.package,
    )


def _resolve_link_target(
    link_in: schemas.PaymentLinkRequest,
) -> tuple[str, float]:
    if link_in.method not in PAYSUITE_METHODS:
        raise HTTPException(
            status_code=400,
            detail="Método inválido: links Paysuite exigem mpesa ou emola.",
        )
    if link_in.purpose == PaymentPurpose.SUBSCRIPTION:
        plan_info = PLAN_CATALOG.get(link_in.plan) if link_in.plan else None
        if plan_info is None or link_in.plan == Plan.FREE:
            raise HTTPException(status_code=400, detail="Plano inválido para link.")
        return f"Assinatura {plan_info['name']}", float(plan_info["price_mzn"])
    package_info = CREDIT_PACKAGE_CATALOG.get(link_in.package)
    if package_info is None:
        raise HTTPException(status_code=400, detail="Pacote de créditos inválido.")
    return f"Créditos ClipForge — {package_info['name']}", float(package_info["price_mzn"])


@app.post(
    "/payments/links", response_model=schemas.PaymentLinkResponse, tags=["payments"]
)
def create_payment_link(
    link_in: schemas.PaymentLinkRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
):
    """Cria um link de pagamento Paysuite (aparece em paysuite.tech/dashboard/payment-links)."""
    title, amount_mzn = _resolve_link_target(link_in)
    if not paysuite.is_configured():
        raise HTTPException(
            status_code=503,
            detail="Pagamentos indisponíveis: PAYSUITE_API_TOKEN não configurado.",
        )
    try:
        data = paysuite.create_payment_link(
            title=title,
            amount_mzn=amount_mzn,
            amount_mode="fixed",
            method=link_in.method,
            description=title,
            return_url=_return_url(request),
        )
    except PaysuiteError as exc:
        raise HTTPException(
            status_code=502, detail=f"Não foi possível criar o link de pagamento: {exc}"
        )
    url = data.get("url")
    if not url:
        raise HTTPException(status_code=502, detail="Paysuite não retornou o link.")
    return schemas.PaymentLinkResponse(
        id=data.get("id"),
        url=url,
        qr_code=data.get("qr_code"),
        title=data.get("title") or title,
        amount_mzn=float(data.get("amount", amount_mzn)),
        currency=data.get("currency") or "MZN",
        method=data.get("method") or link_in.method,
        is_active=bool(data.get("is_active", True)),
    )


@app.get(
    "/payments/{payment_id}", response_model=schemas.PaymentResponse, tags=["payments"]
)
def get_payment(
    payment_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Consulta um pagamento; se ainda estiver pendente, sincroniza com o provider."""
    payment = _get_owned_payment(db, payment_id, current_user)
    if payment.status == PaymentStatus.PENDING:
        payment = payments_service.sync_payment(db, payment)
    return payment


@app.post(
    "/payments/{payment_id}/sync",
    response_model=schemas.PaymentResponse,
    tags=["payments"],
)
def sync_payment(
    payment_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    payment = _get_owned_payment(db, payment_id, current_user)
    return payments_service.sync_payment(db, payment)


async def _handle_paysuite_webhook(request: Request, db: Session):
    raw_body = await request.body()
    if not paysuite.webhook_secret:
        raise HTTPException(status_code=503, detail="Webhook não configurado")
    signature = request.headers.get("X-Signature") or request.headers.get(
        "X-Paysuite-Signature"
    )
    if not paysuite.verify_webhook_signature(raw_body, signature):
        raise HTTPException(status_code=401, detail="Assinatura inválida")
    try:
        event = json.loads(raw_body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise HTTPException(status_code=400, detail="Payload inválido")
    if not isinstance(event, dict):
        raise HTTPException(status_code=400, detail="Payload inválido")
    message, http_status = payments_service.handle_webhook_event(db, event)
    return JSONResponse({"detail": message}, status_code=http_status)


@app.post("/webhook/paysuite", tags=["payments"])
async def paysuite_webhook(request: Request, db: Session = Depends(get_db)):
    """Webhook Paysuite (X-Signature = HMAC-SHA256 do corpo bruto)."""
    return await _handle_paysuite_webhook(request, db)


@app.post("/payments/webhook/paysuite", include_in_schema=False)
async def paysuite_webhook_alias(request: Request, db: Session = Depends(get_db)):
    return await _handle_paysuite_webhook(request, db)


@app.post("/webhook/paypal", tags=["payments"])
async def paypal_webhook(request: Request, db: Session = Depends(get_db)):
    """Webhook PayPal — assinatura verificada pela API oficial (falha fechada)."""
    if not paypal.webhook_id or not paypal.is_configured():
        raise HTTPException(status_code=503, detail="Webhook não configurado")
    raw_body = await request.body()
    try:
        event = json.loads(raw_body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise HTTPException(status_code=400, detail="Payload inválido")
    if not isinstance(event, dict):
        raise HTTPException(status_code=400, detail="Payload inválido")
    headers = {key.lower(): value for key, value in request.headers.items()}
    if not paypal.verify_webhook_signature(headers, event):
        raise HTTPException(status_code=401, detail="Assinatura inválida")
    message, http_status = payments_service.handle_paypal_webhook_event(db, event)
    return JSONResponse({"detail": message}, status_code=http_status)


@app.get("/pagamento/sucesso", response_class=HTMLResponse, include_in_schema=False)
def payment_success_page(
    token: str = "",
    db: Session = Depends(get_db),
):
    # O PayPal acrescenta ?token=<order_id> ao URL de retorno. Capturamos o
    # pedido aprovado aqui para não depender só do webhook para ativar o plano.
    paypal_status = ""
    safe_token = token.strip()[:64]
    if safe_token and paypal.is_configured():
        payment = (
            db.query(Payment)
            .filter(
                Payment.provider == "paypal",
                Payment.provider_payment_id == safe_token,
            )
            .first()
        )
        if payment is not None:
            if payment.status == PaymentStatus.PENDING:
                payment = payments_service.sync_payment(db, payment)
            paypal_status = str(
                getattr(payment.status, "value", payment.status) or ""
            ).lower()

    if paypal_status == "completed":
        title = "Pagamento confirmado"
        message = (
            "O seu pagamento PayPal foi confirmado e a sua subscrição já está ativa. "
            "Pode fechar esta página e voltar à ClipForge IA."
        )
    elif paypal_status == "pending":
        title = "Pagamento em processamento"
        message = (
            "O seu pagamento PayPal está a ser confirmado. A sua subscrição fica ativa "
            "na sua conta em poucos segundos."
        )
    elif paypal_status == "failed":
        title = "Pagamento não concluído"
        message = (
            "O PayPal não concluiu o pagamento. Volte à ClipForge IA e tente novamente."
        )
    else:
        title = "Pagamento recebido"
        message = (
            "Se concluiu o pagamento no PayPal, a sua subscrição é ativada "
            "automaticamente em poucos segundos."
        )

    return HTMLResponse(
        f"""<!doctype html>
<html lang="pt">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ClipForge IA — Pagamento</title>
<style>
  :root {{ color-scheme: light; }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; min-height: 100vh; display: grid; place-items: center;
         background: #F3F5F4; color: #101820;
         font-family: ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif; }}
  main {{ width: min(92vw, 480px); background: #FFFFFF; border: 1px solid #DDE3E0;
         border-radius: 16px; padding: 32px 28px; }}
  .mark {{ width: 40px; height: 40px; border-radius: 10px; background: #0E7C66;
         display: grid; place-items: center; color: #FFFFFF; font-weight: 700; font-size: 18px; }}
  h1 {{ font-size: 22px; line-height: 1.3; margin: 20px 0 8px; letter-spacing: -0.01em; }}
  p {{ margin: 0 0 12px; color: #47525C; font-size: 15px; line-height: 1.55; }}
  a {{ color: #0E7C66; font-size: 14px; text-decoration: none; font-weight: 600; }}
  a:hover {{ text-decoration: underline; }}
</style>
</head>
<body>
  <main>
    <div class="mark" aria-hidden="true">C</div>
    <h1>{escape(title)}</h1>
    <p>{escape(message)}</p>
    <p>Pode fechar esta página e voltar à ClipForge IA.</p>
    <p><a href="/">Voltar à ClipForge IA</a></p>
  </main>
</body>
</html>"""
    )


# =============================================================================
# Endpoint interno (worker -> API)
# =============================================================================
def _require_internal_key(
    x_internal_api_key: Optional[str] = Header(default=None, alias="X-Internal-API-Key"),
):
    if not settings.INTERNAL_API_KEY:
        raise HTTPException(status_code=503, detail="Endpoint interno não configurado")
    if not x_internal_api_key or not hmac.compare_digest(
        x_internal_api_key, settings.INTERNAL_API_KEY
    ):
        raise HTTPException(status_code=401, detail="Chave interna inválida")


@app.post("/internal/payments/{payment_id}/confirm", tags=["internal"])
def confirm_payment_internal(
    payment_id: int,
    db: Session = Depends(get_db),
    _: None = Depends(_require_internal_key),
):
    """Confirma um pagamento pendente (ex.: link Paysuite verificado no painel)."""
    payment = db.query(Payment).filter(Payment.id == payment_id).first()
    if payment is None:
        raise HTTPException(status_code=404, detail="Pagamento não encontrado")
    ok, reason = payments_service.confirm_payment(db, payment)
    if not ok:
        raise HTTPException(
            status_code=409, detail=f"Não foi possível confirmar o pagamento: {reason}"
        )
    db.refresh(payment)
    return schemas.PaymentResponse.model_validate(payment)


@app.post("/internal/tasks/{task_id}/status", tags=["internal"])
def update_task_status_internal(
    task_id: str,
    update: schemas.TaskStatusUpdate,
    db: Session = Depends(get_db),
    _: None = Depends(_require_internal_key),
):
    task = task_service.update_task_status(
        db,
        task_id,
        update.status,
        progress=update.progress,
        video_url=update.video_url,
        error_message=update.error_message,
    )
    if not task:
        raise HTTPException(status_code=404, detail="Tarefa não encontrada")
    return schemas.VideoTaskResponse.model_validate(task)


# =============================================================================
# Créditos
# =============================================================================
@app.get(
    "/credits/balance",
    response_model=credits_schema.CreditBalanceResponse,
    tags=["credits"],
)
def get_credits_balance(
    current_user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    balance = credits_service.get_credit_balance(db, current_user.id)
    record = db.query(UserCredit).filter(UserCredit.user_id == current_user.id).first()
    return {
        "user_id": current_user.id,
        "balance": balance,
        "updated_at": record.updated_at if record else utcnow(),
    }


@app.get(
    "/credits/packages",
    response_model=List[credits_schema.CreditPackageInfo],
    tags=["credits"],
)
def list_credit_packages():
    return credits_schema.CREDIT_PACKAGES


@app.post(
    "/credits/purchase",
    response_model=schemas.CheckoutResponse,
    tags=["payments", "credits"],
)
def purchase_credits(
    purchase_in: credits_schema.CreditPurchaseRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Inicia a compra de um pacote de créditos (créditos só entram após o pagamento)."""
    return _run_checkout(
        db,
        current_user,
        request,
        purpose=PaymentPurpose.CREDITS,
        method=purchase_in.method,
        credit_package=purchase_in.package,
    )


@app.get(
    "/credits/transactions",
    response_model=List[credits_schema.CreditTransactionResponse],
    tags=["credits"],
)
def get_credit_transactions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    limit: int = 50,
):
    return credits_service.get_credit_transactions(db, current_user.id, limit=limit)


@app.get("/credits/video-cost", tags=["credits"])
def get_video_cost(
    current_user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    cost = credits_service.get_video_cost_credits(current_user.plan)
    balance = credits_service.get_credit_balance(db, current_user.id)
    can_afford, error = credits_service.can_afford_video(db, current_user)
    return {
        "cost_credits": cost,
        "current_balance": balance,
        "can_afford": can_afford,
        "error": error,
        "plan": current_user.plan.value,
    }


# =============================================================================
# Tarefas de vídeo
# =============================================================================
@app.post("/videos", response_model=schemas.VideoTaskResponse, tags=["videos"])
def create_video(
    video_in: schemas.VideoTaskCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not (video_in.video_subject or "").strip() and not (
        video_in.video_script or ""
    ).strip():
        raise HTTPException(
            status_code=400, detail="Informe o tema do vídeo ou o roteiro."
        )
    try:
        return task_service.create_video_task(db, current_user, video_in)
    except ValueError as exc:
        raise HTTPException(status_code=402, detail=str(exc))


@app.get("/videos/{task_id}", response_model=schemas.VideoTaskResponse, tags=["videos"])
def get_video(
    task_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    task = task_service.get_video_task(db, task_id, current_user.id)
    if not task:
        raise HTTPException(status_code=404, detail="Vídeo não encontrado")
    return task


@app.delete("/videos/{task_id}", tags=["videos"])
def delete_video(
    task_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    task = task_service.get_video_task(db, task_id, current_user.id)
    if not task:
        raise HTTPException(status_code=404, detail="Vídeo não encontrado")
    db.delete(task)
    db.commit()
    return {"detail": "Vídeo excluído"}


# =============================================================================
# Templates de Roteiro
# =============================================================================
@app.get(
    "/templates/scripts",
    response_model=List[schemas.ScriptTemplateResponse],
    tags=["templates"],
)
def list_script_templates():
    return script_templates.get_all_templates()


@app.post(
    "/templates/scripts/apply",
    response_model=schemas.ApplyTemplateResponse,
    tags=["templates"],
)
def apply_script_template(
    request: schemas.ApplyTemplateRequest,
    current_user: User = Depends(get_current_user),
):
    result = script_templates.apply_template(request.template_id, request.custom_subject)
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    return result


# =============================================================================
# Geração de roteiro com IA (Vercel AI Gateway)
# =============================================================================
def _request_oidc_token(request: Request) -> Optional[str]:
    return request.headers.get("x-vercel-oidc-token")


@app.get("/ai/status", response_model=schemas.AIStatusResponse, tags=["ai"])
def ai_status(request: Request):
    """Estado da geração com IA (o botão só aparece no estúdio se estiver pronta)."""
    info = ai_service.provider_status(_request_oidc_token(request))
    return schemas.AIStatusResponse(
        configured=info["configured"],
        model=info["model"],
        provider=info["provider"],
    )


@app.post("/ai/script", response_model=schemas.ScriptGenerateResponse, tags=["ai"])
def generate_script(
    payload: schemas.ScriptGenerateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
):
    """Gera um roteiro curto (gancho, cenas, narração e hashtags) a partir do tema."""
    subject = payload.subject.strip()
    if len(subject) < 3:
        raise HTTPException(
            status_code=400, detail="Descreva o tema com pelo menos 3 caracteres."
        )
    request_token = _request_oidc_token(request)
    try:
        result = ai_service.generate_script(
            subject=subject,
            aspect_ratio=payload.aspect_ratio,
            duration_seconds=payload.duration_seconds,
            request_token=request_token,
        )
    except ai_service.AIError as exc:
        configured = ai_service.provider_status(request_token)["configured"]
        status_code = 503 if not configured else 502
        raise HTTPException(status_code=status_code, detail=str(exc))
    return schemas.ScriptGenerateResponse(subject=subject, **result)


# =============================================================================
# Recursos visuais gratuitos (Pexels, Pixabay, Openverse, Wikimedia Commons)
# =============================================================================
@app.get(
    "/materials/search",
    response_model=schemas.MaterialSearchResponse,
    tags=["materials"],
)
def search_materials(
    query: str,
    media_type: str = "image",
    count: int = 8,
    current_user: User = Depends(get_current_user),
):
    """Busca imagens/vídeos gratuitos para usar como recursos visuais do vídeo."""
    del current_user
    text = query.strip()
    if len(text) < 2:
        raise HTTPException(
            status_code=400, detail="Escreva pelo menos 2 caracteres para buscar recursos."
        )
    result = materials_service.search_media(text, media_type=media_type, count=count)
    return schemas.MaterialSearchResponse(**result)


# =============================================================================
# Processamento em Lote (CSV)
# =============================================================================
@app.post("/videos/batch", response_model=BatchProcessResponse, tags=["batch"])
async def batch_process_videos(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Processa um CSV com múltiplos roteiros (máx. 100 linhas / 1 MB)."""
    content = await file.read(batch.MAX_BATCH_BYTES + 1)
    return process_csv_batch(content, current_user, db)
