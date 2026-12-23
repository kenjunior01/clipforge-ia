# ClipForge IA — Schemas de Créditos
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from .credits_model import CreditTransactionType, CreditPackage


class CreditBalanceResponse(BaseModel):
    user_id: int
    balance: int
    updated_at: datetime

    class Config:
        from_attributes = True


class CreditTransactionResponse(BaseModel):
    id: int
    type: CreditTransactionType
    amount: int
    description: Optional[str]
    reference_id: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class CreditPackageInfo(BaseModel):
    id: CreditPackage
    name: str
    credits: int
    price_mzn: int
    price_usd: float


class CreditPurchaseRequest(BaseModel):
    package: CreditPackage


class CreditPurchaseResponse(BaseModel):
    transaction_id: int
    package: CreditPackage
    credits_added: int
    new_balance: int
    payment_reference: str
    status: str


# Catálogo de pacotes de créditos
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

# Custo em créditos por tipo de vídeo
VIDEO_COST_CREDITS = {
    "free": 2,        # Vídeo grátis custa 2 créditos
    "starter": 1,     # Starter custa 1 crédito
    "pro": 1,         # Pro custa 1 crédito
    "business": 0,    # Business é ilimitado (0 créditos)
}