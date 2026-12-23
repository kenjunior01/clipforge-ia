# ClipForge IA — Backend SaaS (FastAPI)
import os
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional
from fastapi import FastAPI, Depends, HTTPException, status, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from .config import settings
from .database import Base, engine, get_db
from . import models, schemas, auth, tasks as task_service, payments
from .auth import get_current_user, pwd_context
from .models import User, Plan, Subscription, Payment, PaymentStatus
from . import credits_schema, credits_service
from .credits_model import UserCredit, CreditTransaction, CreditTransactionType
from . import script_templates
from .script_templates import get_all_templates, get_template_by_id, apply_template
from . import batch
from .batch import process_csv_batch, BatchProcessResponse

# Cria tabelas no banco (em produção use Alembic migrations)
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Backend SaaS da ClipForge IA — Geração de vídeos com IA, pagamentos M-Pesa/eMola via Paysuite",
)

# CORS — permite a WebUI (Streamlit) consumir a API
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =============================================================================
# Health check
# =============================================================================
@app.get("/health")
def health():
    return {"status": "ok", "service": settings.APP_NAME, "version": settings.APP_VERSION}


# =============================================================================
# Auth
# =============================================================================
@app.post("/auth/register", response_model=schemas.UserResponse, tags=["auth"])
def register(user_in: schemas.UserCreate, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == user_in.email).first():
        raise HTTPException(status_code=400, detail="Email já cadastrado")
    user = User(
        email=user_in.email,
        password_hash=pwd_context.hash(user_in.password),
        full_name=user_in.full_name,
        phone=user_in.phone,
        plan=Plan.FREE,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@app.post("/auth/token", response_model=schemas.Token, tags=["auth"])
def login(user_in: schemas.UserLogin, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == user_in.email).first()
    if not user or not auth.verify_password(user_in.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Credenciais inválidas")
    access_token = auth.create_access_token(data={"user_id": user.id})
    return {"access_token": access_token, "token_type": "bearer"}


@app.get("/auth/me", response_model=schemas.UserResponse, tags=["auth"])
def me(current_user: User = Depends(get_current_user)):
    return current_user


# =============================================================================
# Usuário / Estatísticas
# =============================================================================
@app.get("/users/me/stats", response_model=schemas.UserStats, tags=["users"])
def user_stats(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return task_service.get_user_stats(db, current_user)


@app.get("/users/me/videos", response_model=List[schemas.VideoTaskResponse], tags=["users"])
def list_videos(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return task_service.list_user_videos(db, current_user.id)


# =============================================================================
# Planos
# =============================================================================
PLANS_CATALOG = [
    schemas.PlanInfo(
        id=Plan.FREE,
        name="Grátis",
        price_mzn=0,
        videos_per_month=5,
        max_duration_seconds=60,
        features=["roteiro_ia", "legendas", "musica_fundo"],
    ),
    schemas.PlanInfo(
        id=Plan.STARTER,
        name="Starter",
        price_mzn=150,
        videos_per_month=30,
        max_duration_seconds=120,
        features=["roteiro_ia", "legendas", "musica_fundo", "sem_marca_dagua", "upload_imagens"],
    ),
    schemas.PlanInfo(
        id=Plan.PRO,
        name="Pro",
        price_mzn=350,
        videos_per_month=100,
        max_duration_seconds=300,
        features=["roteiro_ia", "legendas", "musica_fundo", "sem_marca_dagua", "upload_imagens", "publicacao_auto", "suporte_prioritario"],
    ),
    schemas.PlanInfo(
        id=Plan.BUSINESS,
        name="Business",
        price_mzn=750,
        videos_per_month=-1,
        max_duration_seconds=600,
        features=["roteiro_ia", "legendas", "musica_fundo", "sem_marca_dagua", "upload_imagens", "publicacao_auto", "suporte_prioritario", "api_acesso", "multi_usuario"],
    ),
]


@app.get("/plans", response_model=List[schemas.PlanInfo], tags=["plans"])
def list_plans():
    return PLANS_CATALOG


@app.post("/users/me/subscribe", response_model=schemas.SubscriptionResponse, tags=["plans"])
def subscribe(
    sub_in: schemas.SubscriptionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    plan_info = next((p for p in PLANS_CATALOG if p.id == sub_in.plan), None)
    if not plan_info:
        raise HTTPException(status_code=400, detail="Plano inválido")

    # Atualiza o plano do usuário
    current_user.plan = sub_in.plan
    current_user.videos_used_this_month = 0
    current_user.month_started_at = datetime.now(timezone.utc)
    db.add(current_user)

    # Cria registro de assinatura
    subscription = Subscription(
        user_id=current_user.id,
        plan=sub_in.plan,
        price_mzn=float(plan_info.price_mzn),
        status="active",
        started_at=datetime.now(timezone.utc),
        auto_renew=True,
    )
    db.add(subscription)
    db.commit()
    db.refresh(subscription)
    return subscription


# =============================================================================
# Tarefas de vídeo
# =============================================================================
@app.post("/videos", response_model=schemas.VideoTaskResponse, tags=["videos"])
def create_video(
    video_in: schemas.VideoTaskCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    video_task = task_service.create_video_task(db, current_user, video_in)
    return video_task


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
# Pagamentos (Paysuite — M-Pesa / eMola)
# =============================================================================
@app.post("/payments/create", response_model=Dict[str, Any], tags=["payments"])
def create_payment(
    payment_in: schemas.PaymentCreate,
    current_user: User = Depends(get_current_user),
):
    if payment_in.operator not in ("m-pesa", "emola"):
        raise HTTPException(status_code=400, detail="Operadora inválida. Use m-pesa ou emola.")

    reference = f"CF-{current_user.id}-{int(datetime.now(timezone.utc).timestamp())}"

    try:
        result = payments.paysuite.create_payment(
            amount_mzn=payment_in.amount_mzn,
            operator=payment_in.operator,
            phone=payment_in.phone,
            reference=reference,
            description=payment_in.description or "Pagamento ClipForge IA",
            callback_url=f"{settings.PAYSUITE_BASE_URL}/webhook/paysuite",
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Erro ao criar pagamento: {str(exc)}")

    # Salva pagamento pendente no banco
    db_payment = Payment(
        user_id=current_user.id,
        amount_mzn=payment_in.amount_mzn,
        operator=payment_in.operator,
        phone=payment_in.phone,
        paysuite_reference=result.get("reference", reference),
        status=PaymentStatus.PENDING,
        description=payment_in.description,
    )
    # Precisamos do db aqui; injetamos manualmente
    from .database import SessionLocal
    db = SessionLocal()
    db.add(db_payment)
    db.commit()
    db.refresh(db_payment)
    db.close()

    return {
        "payment_id": db_payment.id,
        "reference": reference,
        "status": "pending",
        "paysuite_response": result,
    }


@app.get("/payments/{payment_id}", response_model=schemas.PaymentResponse, tags=["payments"])
def get_payment(
    payment_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    payment = (
        db.query(Payment)
        .filter(Payment.id == payment_id, Payment.user_id == current_user.id)
        .first()
    )
    if not payment:
        raise HTTPException(status_code=404, detail="Pagamento não encontrado")
    return payment


@app.post("/webhook/paysuite", tags=["payments"])
async def paysuite_webhook(request: Request, db: Session = Depends(get_db)):
    """Webhook do Paysuite para confirmação de pagamento."""
    payload = await request.body()
    signature = request.headers.get("X-Paysuite-Signature", "")

    if not payments.paysuite.verify_webhook_signature(payload, signature):
        raise HTTPException(status_code=401, detail="Assinatura inválida")

    import json
    data = json.loads(payload)
    reference = data.get("reference")
    status_str = data.get("status")

    payment = db.query(Payment).filter(Payment.paysuite_reference == reference).first()
    if not payment:
        return JSONResponse({"detail": "Pagamento não encontrado"}, status_code=404)

    if status_str == "completed":
        payment.status = PaymentStatus.COMPLETED
        payment.completed_at = datetime.now(timezone.utc)
        # Atualiza plano do usuário se for pagamento de assinatura
        user = db.query(User).filter(User.id == payment.user_id).first()
        if user and payment.amount_mzn >= 150:
            # Upgrade para Starter como mínimo quando paga
            if user.plan == Plan.FREE:
                user.plan = Plan.STARTER
                user.videos_used_this_month = 0
                user.month_started_at = datetime.now(timezone.utc)
        db.commit()
    elif status_str == "failed":
        payment.status = PaymentStatus.FAILED

    db.commit()
    return {"detail": "Webhook processado"}


# =============================================================================
# Endpoint para o worker atualizar status da tarefa (chamado internamente)
# =============================================================================
@app.post("/internal/tasks/{task_id}/status", tags=["internal"])
def update_task_status_internal(
    task_id: str,
    status: str,
    progress: Optional[int] = None,
    video_url: Optional[str] = None,
    error_message: Optional[str] = None,
    db: Session = Depends(get_db),
):
    from .models import TaskStatus
    try:
        ts = TaskStatus(status)
    except ValueError:
        raise HTTPException(status_code=400, detail="Status inválido")
    task = task_service.update_task_status(
        db, task_id, ts, progress=progress, video_url=video_url, error_message=error_message
    )
    if not task:
        raise HTTPException(status_code=404, detail="Tarefa não encontrada")
    return task


# =============================================================================
# Créditos
# =============================================================================

@app.get("/credits/balance", response_model=schemas.CreditBalanceResponse, tags=["credits"])
def get_credits_balance(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    balance = credits_service.get_credit_balance(db, current_user.id)
    credits_record = db.query(UserCredit).filter(UserCredit.user_id == current_user.id).first()
    updated_at = credits_record.updated_at if credits_record else datetime.now(timezone.utc)
    return {
        "user_id": current_user.id,
        "balance": balance,
        "updated_at": updated_at,
    }


@app.get("/credits/packages", response_model=List[schemas.CreditPackageInfo], tags=["credits"])
def list_credit_packages():
    return CREDIT_PACKAGES


@app.post("/credits/purchase", response_model=schemas.CreditPurchaseResponse, tags=["credits"])
def purchase_credits(
    purchase_in: schemas.CreditPurchaseRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    package = next((p for p in CREDIT_PACKAGES if p.id == purchase_in.package), None)
    if not package:
        raise HTTPException(status_code=400, detail="Pacote de créditos inválido")

    # Cria pagamento pendente (será confirmado pelo webhook do Paysuite)
    import uuid
    reference = f"CR-{current_user.id}-{int(datetime.now(timezone.utc).timestamp())}-{uuid.uuid4().hex[:8]}"

    # Adiciona créditos como pendente (será confirmado após pagamento)
    # Por simplicidade, adiciona imediatamente; em produção, esperar confirmação do webhook
    transaction = credits_service.add_credits(
        db,
        current_user.id,
        package.credits,
        description=f"Compra de pacote: {package.name}",
        reference_id=reference,
        transaction_type=CreditTransactionType.PURCHASE,
    )

    return {
        "transaction_id": transaction.id,
        "package": package.id,
        "credits_added": package.credits,
        "new_balance": credits_service.get_credit_balance(db, current_user.id),
        "payment_reference": reference,
        "status": "completed",
    }


@app.get("/credits/transactions", response_model=List[schemas.CreditTransactionResponse], tags=["credits"])
def get_credit_transactions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    limit: int = 50,
):
    return credits_service.get_credit_transactions(db, current_user.id, limit=limit)


@app.get("/credits/video-cost", tags=["credits"])
def get_video_cost(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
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
# Templates de Roteiro
# =============================================================================

@app.get("/templates/scripts", response_model=List[schemas.ScriptTemplateResponse], tags=["templates"])
def list_script_templates():
    return get_all_templates()


@app.post("/templates/scripts/apply", response_model=schemas.ApplyTemplateResponse, tags=["templates"])
def apply_script_template(
    request: schemas.ApplyTemplateRequest,
    current_user: User = Depends(get_current_user),
):
    result = apply_template(request.template_id, request.custom_subject)
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    return result


# =============================================================================
# Processamento em Lote (CSV)
# =============================================================================

@app.post("/videos/batch", response_model=BatchProcessResponse, tags=["batch"])
def batch_process_videos(
    file: UploadFile,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Processa um arquivo CSV com múltiplos roteiros para geração em lote."""
    content = file.file.read()
    return process_csv_batch(content, current_user, db)


# =============================================================================
# Root
# =============================================================================
@app.get("/", tags=["root"])
def root():
    return {
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "docs": "/docs",
        "health": "/health",
    }