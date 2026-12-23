# ClipForge IA — Schemas Pydantic (validação de API)
from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List
from datetime import datetime
from .models import Plan, TaskStatus, PaymentStatus


# ---------- Usuários ----------

class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=6)
    full_name: Optional[str] = None
    phone: Optional[str] = None


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    id: int
    email: str
    full_name: Optional[str]
    phone: Optional[str]
    plan: Plan
    videos_used_this_month: int
    is_active: bool
    is_verified: bool
    created_at: datetime

    class Config:
        from_attributes = True


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    user_id: Optional[int] = None


# ---------- Assinaturas / Planos ----------

class PlanInfo(BaseModel):
    id: Plan
    name: str
    price_mzn: int
    videos_per_month: int
    max_duration_seconds: int
    features: List[str]


class SubscriptionCreate(BaseModel):
    plan: Plan


class SubscriptionResponse(BaseModel):
    id: int
    plan: Plan
    price_mzn: float
    status: str
    started_at: datetime
    expires_at: Optional[datetime]

    class Config:
        from_attributes = True


# ---------- Tarefas de vídeo ----------

class VideoTaskCreate(BaseModel):
    video_subject: Optional[str] = None
    video_script: Optional[str] = None
    aspect_ratio: str = "9:16"
    video_count: int = 1
    watermark_url: Optional[str] = None


class VideoTaskResponse(BaseModel):
    id: int
    task_id: str
    title: Optional[str]
    status: TaskStatus
    progress: int
    video_url: Optional[str]
    thumbnail_url: Optional[str]
    watermark_url: Optional[str]
    duration_seconds: Optional[int]
    error_message: Optional[str]
    created_at: datetime
    completed_at: Optional[datetime]

    class Config:
        from_attributes = True


# ---------- Pagamentos ----------

class PaymentCreate(BaseModel):
    amount_mzn: float
    operator: str  # m-pesa, emola
    phone: str
    description: Optional[str] = None


class PaymentResponse(BaseModel):
    id: int
    amount_mzn: float
    currency: str
    operator: str
    phone: str
    paysuite_reference: Optional[str]
    status: PaymentStatus
    created_at: datetime

    class Config:
        from_attributes = True


# ---------- Créditos ----------

class CreditBalanceResponse(BaseModel):
    user_id: int
    balance: int
    updated_at: datetime

    class Config:
        from_attributes = True


class CreditTransactionResponse(BaseModel):
    id: int
    type: str
    amount: int
    description: Optional[str] = None
    reference_id: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class CreditPackageInfo(BaseModel):
    id: str
    name: str
    credits: int
    price_mzn: int
    price_usd: float


class CreditPurchaseRequest(BaseModel):
    package: str


class CreditPurchaseResponse(BaseModel):
    transaction_id: int
    package: str
    credits_added: int
    new_balance: int
    payment_reference: str
    status: str


# ---------- Templates de Roteiro ----------

class ScriptTemplateResponse(BaseModel):
    id: str
    name: str
    niche: str
    description: str
    subject_placeholder: str
    script_structure: List[str]
    estimated_duration: int
    target_platform: str


class ApplyTemplateRequest(BaseModel):
    template_id: str
    custom_subject: Optional[str] = ""


class ApplyTemplateResponse(BaseModel):
    template_id: str
    template_name: str
    niche: str
    subject: str
    script: str
    estimated_duration: int
    target_platform: str
    structure: List[str]


# ---------- Estatísticas ----------

class UserStats(BaseModel):
    total_videos: int
    videos_this_month: int
    videos_limit: int
    plan: Plan