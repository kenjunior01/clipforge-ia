# ClipForge IA — Schemas Pydantic (validação de API)
from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from credits_model import CreditPackage
from credits_schema import CreditPackageInfo
from models import PaymentPurpose, PaymentStatus, Plan, TaskStatus

PaymentMethod = Literal["mpesa", "emola", "paypal", "link"]


# ---------- Usuários ----------

class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=6, max_length=72)
    full_name: Optional[str] = Field(default=None, max_length=255)
    phone: Optional[str] = Field(default=None, max_length=30)


class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(..., max_length=72)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: Optional[str]
    phone: Optional[str]
    plan: Plan
    videos_used_this_month: int
    is_active: bool
    is_verified: bool
    created_at: datetime


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


# ---------- Planos ----------

class PlanInfo(BaseModel):
    id: Plan
    name: str
    price_mzn: int
    price_usd: float = 0
    videos_per_month: int
    max_duration_seconds: int
    monthly_credits: int = 0
    features: List[str]


class SubscriptionCreate(BaseModel):
    plan: Plan
    method: PaymentMethod


# ---------- Pagamentos / Checkout ----------

class CheckoutRequest(BaseModel):
    purpose: PaymentPurpose
    plan: Optional[Plan] = None
    package: Optional[CreditPackage] = None
    method: PaymentMethod


class CheckoutResponse(BaseModel):
    payment_id: int
    reference: str
    purpose: PaymentPurpose
    plan: Optional[Plan] = None
    credit_package: Optional[CreditPackage] = None
    amount_mzn: float
    amount_charged: Optional[float] = None
    currency: str = "MZN"
    provider: str = "paysuite"
    method: str
    status: PaymentStatus
    checkout_url: Optional[str] = None
    paysuite_payment_id: Optional[str] = None
    provider_payment_id: Optional[str] = None
    created_at: datetime


class PaymentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    purpose: PaymentPurpose
    plan: Optional[Plan]
    credit_package: Optional[CreditPackage]
    amount_mzn: float
    amount_charged: Optional[float] = None
    currency: str
    provider: str = "paysuite"
    method: str
    phone: Optional[str]
    reference: str
    paysuite_payment_id: Optional[str]
    provider_payment_id: Optional[str] = None
    checkout_url: Optional[str]
    status: PaymentStatus
    description: Optional[str]
    created_at: datetime
    completed_at: Optional[datetime]


class PaymentLinkRequest(BaseModel):
    purpose: PaymentPurpose
    plan: Optional[Plan] = None
    package: Optional[CreditPackage] = None
    method: PaymentMethod


class PaymentLinkResponse(BaseModel):
    id: Optional[str] = None
    url: str
    qr_code: Optional[str] = None
    title: str
    amount_mzn: float
    currency: str = "MZN"
    method: str
    is_active: bool = True


class PaymentOptionsResponse(BaseModel):
    paysuite_configured: bool
    paypal_configured: bool = False
    methods: List[str]
    plans: List[PlanInfo]
    credit_packages: List[CreditPackageInfo]
    payment_links: Dict[str, Any]


# ---------- Tarefas de vídeo ----------

class VideoTaskCreate(BaseModel):
    video_subject: Optional[str] = Field(default=None, max_length=500)
    video_script: Optional[str] = Field(default=None, max_length=20000)
    aspect_ratio: Literal["9:16", "16:9", "1:1"] = "9:16"
    watermark_url: Optional[str] = Field(default=None, max_length=1000)


class VideoTaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    task_id: str
    title: Optional[str]
    video_subject: Optional[str] = None
    aspect_ratio: str = "9:16"
    status: TaskStatus
    progress: int
    video_url: Optional[str]
    thumbnail_url: Optional[str]
    watermark_url: Optional[str]
    duration_seconds: Optional[int]
    error_message: Optional[str]
    created_at: datetime
    completed_at: Optional[datetime]


class TaskStatusUpdate(BaseModel):
    status: TaskStatus
    progress: Optional[int] = Field(default=None, ge=0, le=100)
    video_url: Optional[str] = Field(default=None, max_length=500)
    error_message: Optional[str] = Field(default=None, max_length=2000)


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


# ---------- Geração de roteiro com IA ----------

class ScriptGenerateRequest(BaseModel):
    subject: str = Field(..., min_length=3, max_length=300)
    aspect_ratio: Literal["9:16", "16:9", "1:1"] = "9:16"
    duration_seconds: Optional[int] = Field(default=None, ge=15, le=180)


class ScriptGenerateResponse(BaseModel):
    subject: str
    title: str
    hook: str
    scenes: List[str]
    script: str
    hashtags: List[str]
    model: str


class AIStatusResponse(BaseModel):
    configured: bool
    model: str
