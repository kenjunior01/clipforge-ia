# ClipForge IA — Schemas de Créditos
from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict

from credits_model import CreditPackage, CreditTransactionType

PaymentMethod = Literal["mpesa", "emola", "paypal", "link"]


class CreditBalanceResponse(BaseModel):
    user_id: int
    balance: int
    updated_at: datetime


class CreditTransactionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    type: CreditTransactionType
    amount: int
    description: Optional[str]
    reference_id: Optional[str]
    created_at: datetime


class CreditPackageInfo(BaseModel):
    id: CreditPackage
    name: str
    credits: int
    price_mzn: int
    price_usd: float


class CreditPurchaseRequest(BaseModel):
    package: CreditPackage
    method: PaymentMethod


# Catálogo de pacotes de créditos (preços em MZN)
CREDIT_PACKAGES = [
    CreditPackageInfo(
        id=CreditPackage.PACK_10,
        name="10 Créditos",
        credits=10,
        price_mzn=100,
        price_usd=1.60,
    ),
    CreditPackageInfo(
        id=CreditPackage.PACK_50,
        name="50 Créditos",
        credits=50,
        price_mzn=450,
        price_usd=7.20,
    ),
    CreditPackageInfo(
        id=CreditPackage.PACK_100,
        name="100 Créditos",
        credits=100,
        price_mzn=800,
        price_usd=12.80,
    ),
]

# Custo em créditos por vídeo, conforme o plano
VIDEO_COST_CREDITS = {
    "free": 2,
    "starter": 1,
    "pro": 1,
    "business": 0,
}
