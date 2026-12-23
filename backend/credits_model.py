# ClipForge IA — Sistema de Créditos
import enum
from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, Boolean, DateTime, ForeignKey, Float, Enum
)
from sqlalchemy.orm import relationship
from .database import Base


class CreditTransactionType(str, enum.Enum):
    PURCHASE = "purchase"      # Compra de créditos
    CONSUMPTION = "consumption"  # Consumo por geração de vídeo
    REFUND = "refund"          # Estorno
    BONUS = "bonus"            # Crédito bônus (boas-vindas, promoção)


class CreditPackage(str, enum.Enum):
    PACK_10 = "pack_10"
    PACK_50 = "pack_50"
    PACK_100 = "pack_100"


class UserCredit(Base):
    __tablename__ = "user_credits"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    balance = Column(Integer, default=0, nullable=False)  # Saldo atual de créditos
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    user = relationship("User", back_populates="credits")


class CreditTransaction(Base):
    __tablename__ = "credit_transactions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    type = Column(Enum(CreditTransactionType), nullable=False)
    amount = Column(Integer, nullable=False)  # Quantidade de créditos (positivo ou negativo)
    description = Column(String(255), nullable=True)
    reference_id = Column(String(64), nullable=True)  # ID do vídeo, pagamento, etc.
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    user = relationship("User")