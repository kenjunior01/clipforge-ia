# ClipForge IA — Lógica de negócio de Créditos
from typing import Optional, Tuple
from sqlalchemy.orm import Session
from .models import User, Plan
from .credits_model import UserCredit, CreditTransaction, CreditTransactionType
from .credits_schema import CREDIT_PACKAGES, VIDEO_COST_CREDITS


def get_or_create_user_credits(db: Session, user: User) -> UserCredit:
    """Obtém ou cria o registro de créditos do usuário."""
    credits = db.query(UserCredit).filter(UserCredit.user_id == user.id).first()
    if not credits:
        credits = UserCredit(user_id=user.id, balance=0)
        db.add(credits)
        db.commit()
        db.refresh(credits)
    return credits


def get_credit_balance(db: Session, user_id: int) -> int:
    """Retorna o saldo atual de créditos do usuário."""
    credits = db.query(UserCredit).filter(UserCredit.user_id == user_id).first()
    return credits.balance if credits else 0


def add_credits(
    db: Session,
    user_id: int,
    amount: int,
    description: str,
    reference_id: Optional[str] = None,
    transaction_type: CreditTransactionType = CreditTransactionType.PURCHASE,
) -> CreditTransaction:
    """Adiciona créditos ao saldo do usuário."""
    credits = get_or_create_user_credits(db, db.query(User).filter(User.id == user_id).first())
    credits.balance += amount
    credits.updated_at = __import__("datetime").datetime.utcnow()

    transaction = CreditTransaction(
        user_id=user_id,
        type=transaction_type,
        amount=amount,
        description=description,
        reference_id=reference_id,
    )
    db.add(transaction)
    db.commit()
    db.refresh(transaction)
    return transaction


def consume_credits(
    db: Session,
    user_id: int,
    amount: int,
    description: str,
    reference_id: Optional[str] = None,
) -> Tuple[bool, Optional[str]]:
    """Consome créditos do usuário. Retorna (sucesso, erro)."""
    credits = db.query(UserCredit).filter(UserCredit.user_id == user_id).first()
    if not credits or credits.balance < amount:
        return False, "Créditos insuficientes"

    credits.balance -= amount
    credits.updated_at = __import__("datetime").datetime.utcnow()

    transaction = CreditTransaction(
        user_id=user_id,
        type=CreditTransactionType.CONSUMPTION,
        amount=-amount,
        description=description,
        reference_id=reference_id,
    )
    db.add(transaction)
    db.commit()
    return True, None


def get_credit_transactions(
    db: Session,
    user_id: int,
    limit: int = 50,
) -> list:
    """Retorna o histórico de transações de créditos."""
    return (
        db.query(CreditTransaction)
        .filter(CreditTransaction.user_id == user_id)
        .order_by(CreditTransaction.created_at.desc())
        .limit(limit)
        .all()
    )


def get_video_cost_credits(plan: Plan) -> int:
    """Retorna o custo em créditos para gerar um vídeo baseado no plano."""
    plan_name = plan.value if hasattr(plan, "value") else str(plan)
    return VIDEO_COST_CREDITS.get(plan_name, 2)


def can_afford_video(db: Session, user: User) -> Tuple[bool, Optional[str]]:
    """Verifica se o usuário pode pagar o custo do vídeo em créditos."""
    # Usuários no plano Business não pagam créditos
    if user.plan == Plan.BUSINESS:
        return True, None

    cost = get_video_cost_credits(user.plan)
    balance = get_credit_balance(db, user.id)

    if balance < cost:
        return False, (
            f"Créditos insuficientes. Você tem {balance} crédito(s), "
            f"mas este vídeo custa {cost} crédito(s)."
        )

    return True, None