# ClipForge IA — Modelos do banco de dados
import enum
import json
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from credits_model import CreditPackage, CreditTransaction, UserCredit  # noqa: F401
from database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Plan(str, enum.Enum):
    FREE = "free"
    STARTER = "starter"
    PRO = "pro"
    BUSINESS = "business"


class TaskStatus(str, enum.Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class PaymentStatus(str, enum.Enum):
    PENDING = "pending"
    COMPLETED = "completed"
    FAILED = "failed"
    REFUNDED = "refunded"


class PaymentPurpose(str, enum.Enum):
    SUBSCRIPTION = "subscription"
    CREDITS = "credits"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    full_name = Column(String(255), nullable=True)
    phone = Column(String(50), nullable=True)  # M-Pesa / eMola
    plan = Column(Enum(Plan), default=Plan.FREE, nullable=False)
    videos_used_this_month = Column(Integer, default=0, nullable=False)
    month_started_at = Column(DateTime, default=utcnow, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    is_verified = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    videos = relationship("VideoTask", back_populates="user", cascade="all, delete-orphan")
    payments = relationship("Payment", back_populates="user", cascade="all, delete-orphan")
    subscriptions = relationship(
        "Subscription", back_populates="user", cascade="all, delete-orphan"
    )
    credits = relationship(
        "UserCredit", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )


class Subscription(Base):
    __tablename__ = "subscriptions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    plan = Column(Enum(Plan), nullable=False)
    price_mzn = Column(Float, nullable=False)
    status = Column(String(50), default="active", nullable=False)  # active, expired, cancelled
    started_at = Column(DateTime, default=utcnow, nullable=False)
    expires_at = Column(DateTime, nullable=True)
    auto_renew = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    user = relationship("User", back_populates="subscriptions")


class VideoTask(Base):
    __tablename__ = "video_tasks"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    task_id = Column(String(64), unique=True, index=True, nullable=False)  # UUID do worker
    title = Column(String(255), nullable=True)
    script = Column(Text, nullable=True)
    video_subject = Column(String(500), nullable=True)
    aspect_ratio = Column(String(10), default="9:16", nullable=False)
    status = Column(Enum(TaskStatus), default=TaskStatus.PENDING, nullable=False)
    progress = Column(Integer, default=0, nullable=False)
    video_url = Column(String(500), nullable=True)
    thumbnail_url = Column(String(500), nullable=True)
    watermark_url = Column(String(500), nullable=True)
    duration_seconds = Column(Integer, nullable=True)
    error_message = Column(Text, nullable=True)
    materials_json = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)
    completed_at = Column(DateTime, nullable=True)

    user = relationship("User", back_populates="videos")

    @property
    def materials(self) -> list:
        """Recursos visuais selecionados (lista JSON guardada em materials_json)."""
        raw = self.materials_json
        if not raw:
            return []
        try:
            parsed = json.loads(raw)
        except (TypeError, ValueError):
            return []
        return parsed if isinstance(parsed, list) else []


class Payment(Base):
    __tablename__ = "payments"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    purpose = Column(
        Enum(PaymentPurpose), default=PaymentPurpose.SUBSCRIPTION, nullable=False
    )
    plan = Column(Enum(Plan), nullable=True)  # preenchido quando purpose=subscription
    credit_package = Column(Enum(CreditPackage), nullable=True)  # purpose=credits
    amount_mzn = Column(Float, nullable=False)
    # Valor efetivamente cobrado pelo provider, na moeda `currency`
    # (MZN via Paysuite; USD via PayPal). Nulo em registos antigos -> usa amount_mzn.
    amount_charged = Column(Float, nullable=True)
    currency = Column(String(10), default="MZN", nullable=False)
    provider = Column(
        String(20), default="paysuite", server_default="paysuite", nullable=False
    )  # paysuite | paypal
    method = Column(String(20), nullable=False)  # mpesa | emola | paypal
    phone = Column(String(50), nullable=True)
    # Nossa referência (ASCII alfanumérica, <= 50) enviada à Paysuite
    reference = Column(String(64), unique=True, index=True, nullable=False)
    paysuite_payment_id = Column(String(64), unique=True, index=True, nullable=True)
    # ID do pedido PayPal (Orders v2)
    provider_payment_id = Column(
        String(64), unique=True, index=True, nullable=True
    )
    checkout_url = Column(String(1000), nullable=True)
    status = Column(
        Enum(PaymentStatus), default=PaymentStatus.PENDING, nullable=False, index=True
    )
    description = Column(Text, nullable=True)
    # Preenchido uma única vez quando o pagamento é entregue (idempotência)
    fulfilled_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)
    completed_at = Column(DateTime, nullable=True)

    user = relationship("User", back_populates="payments")
