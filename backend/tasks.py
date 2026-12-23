# ClipForge IA — Gerenciamento de tarefas de vídeo
import json
import uuid
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from catalog import PLAN_CATALOG
from credits_model import CreditTransaction, CreditTransactionType
from credits_service import (
    add_credits,
    can_afford_video,
    consume_credits,
    get_video_cost_credits,
)
from models import Plan, TaskStatus, User, VideoTask, utcnow
from schemas import UserStats, VideoTaskCreate

PLAN_LIMITS = {
    plan: {
        "videos_per_month": info["videos_per_month"],
        "max_duration": info["max_duration_seconds"],
    }
    for plan, info in PLAN_CATALOG.items()
}


def reset_monthly_counter_if_needed(user: User, db: Session) -> None:
    """Reinicia o contador mensal de vídeos quando muda o mês (UTC)."""
    now = utcnow()
    stored = user.month_started_at
    if stored is None or (now.year, now.month) != (stored.year, stored.month):
        user.videos_used_this_month = 0
        user.month_started_at = now
        db.commit()


def can_create_video(user: User, db: Session) -> tuple[bool, Optional[str]]:
    """Verifica o limite mensal de vídeos do plano."""
    reset_monthly_counter_if_needed(user, db)
    limits = PLAN_LIMITS.get(user.plan, PLAN_LIMITS[Plan.FREE])

    if limits["videos_per_month"] == -1:
        return True, None

    if user.videos_used_this_month >= limits["videos_per_month"]:
        return False, (
            f"Limite mensal atingido: {limits['videos_per_month']} vídeos. "
            f"Upgrade seu plano para continuar."
        )

    return True, None


def _serialize_materials(materials: Any) -> Optional[str]:
    """Guarda apenas os campos conhecidos dos recursos visuais escolhidos."""
    if not materials:
        return None
    allowed = (
        "id",
        "provider",
        "media_type",
        "title",
        "preview_url",
        "url",
        "page_url",
        "author",
        "license",
        "width",
        "height",
        "duration",
    )
    cleaned: List[Dict[str, Any]] = []
    for item in list(materials)[:8]:
        data = item.model_dump() if hasattr(item, "model_dump") else dict(item)
        entry = {key: data[key] for key in allowed if data.get(key) is not None}
        if entry.get("preview_url") and entry.get("url"):
            cleaned.append(entry)
    return json.dumps(cleaned, ensure_ascii=False) if cleaned else None


def create_video_task(
    db: Session,
    user: User,
    data: VideoTaskCreate,
) -> VideoTask:
    """Cria uma tarefa de geração de vídeo, cobrando cota e créditos atomicamente."""
    subject = (data.video_subject or "").strip() or None
    script = (data.video_script or "").strip() or None
    if not subject and not script:
        raise ValueError("Informe o tema do vídeo ou o roteiro.")

    # Serializa pedidos concorrentes do mesmo utilizador (no-op em SQLite) para
    # que a cota mensal e os créditos não possam ser gastos em duplicado.
    locked_user = (
        db.query(User)
        .filter(User.id == user.id)
        .with_for_update()
        .populate_existing()
        .first()
    )
    if locked_user is not None:
        user = locked_user

    allowed, reason = can_create_video(user, db)
    if not allowed:
        raise ValueError(reason)

    can_afford, credit_error = can_afford_video(db, user)
    if not can_afford:
        raise ValueError(credit_error)

    task_id = str(uuid.uuid4())
    video_task = VideoTask(
        user_id=user.id,
        task_id=task_id,
        title=subject or "Vídeo sem título",
        script=script,
        video_subject=subject,
        aspect_ratio=data.aspect_ratio,
        watermark_url=data.watermark_url,
        materials_json=_serialize_materials(getattr(data, "materials", None)),
        status=TaskStatus.PENDING,
        progress=0,
    )
    db.add(video_task)
    user.videos_used_this_month += 1

    if user.plan != Plan.BUSINESS:
        cost = get_video_cost_credits(user.plan)
        success, error = consume_credits(
            db,
            user.id,
            cost,
            description=f"Geração de vídeo: {subject or 'sem título'}",
            reference_id=task_id,
            commit=False,
        )
        if not success:
            db.rollback()
            raise ValueError(error or "Créditos insuficientes")

    db.commit()
    db.refresh(video_task)
    return video_task


def get_video_task(db: Session, task_id: str, user_id: int) -> Optional[VideoTask]:
    """Busca uma tarefa de vídeo garantindo que pertence ao usuário."""
    return (
        db.query(VideoTask)
        .filter(VideoTask.task_id == task_id, VideoTask.user_id == user_id)
        .first()
    )


def list_user_videos(db: Session, user_id: int) -> list[VideoTask]:
    """Lista as tarefas do usuário, mais recentes primeiro."""
    return (
        db.query(VideoTask)
        .filter(VideoTask.user_id == user_id)
        .order_by(VideoTask.created_at.desc(), VideoTask.id.desc())
        .all()
    )


def _refund_failed_task(db: Session, task: VideoTask) -> None:
    """Devolve os créditos e a cota mensal de uma tarefa que falhou (uma única vez)."""
    charge = (
        db.query(CreditTransaction)
        .filter(
            CreditTransaction.user_id == task.user_id,
            CreditTransaction.reference_id == task.task_id,
            CreditTransaction.type == CreditTransactionType.CONSUMPTION,
        )
        .first()
    )
    already_refunded = (
        db.query(CreditTransaction)
        .filter(
            CreditTransaction.user_id == task.user_id,
            CreditTransaction.reference_id == task.task_id,
            CreditTransaction.type == CreditTransactionType.REFUND,
        )
        .first()
    )
    if charge is None or already_refunded is not None:
        return

    add_credits(
        db,
        task.user_id,
        abs(int(charge.amount)),
        description="Estorno: falha na geração do vídeo",
        reference_id=task.task_id,
        transaction_type=CreditTransactionType.REFUND,
        commit=False,
    )
    owner = db.get(User, task.user_id)
    if owner is not None and owner.videos_used_this_month > 0:
        owner.videos_used_this_month -= 1


def update_task_status(
    db: Session,
    task_id: str,
    status: TaskStatus,
    progress: Optional[int] = None,
    video_url: Optional[str] = None,
    error_message: Optional[str] = None,
) -> Optional[VideoTask]:
    """Atualiza o status de uma tarefa (chamado pelo worker)."""
    task = db.query(VideoTask).filter(VideoTask.task_id == task_id).first()
    if not task:
        return None
    previous_status = task.status
    task.status = status
    if progress is not None:
        task.progress = progress
    if video_url is not None:
        task.video_url = video_url
    if error_message is not None:
        task.error_message = error_message
    if status == TaskStatus.COMPLETED:
        task.completed_at = utcnow()
    elif status == TaskStatus.FAILED and previous_status != TaskStatus.FAILED:
        task.completed_at = utcnow()
        _refund_failed_task(db, task)
    db.commit()
    db.refresh(task)
    return task


def get_user_stats(db: Session, user: User) -> UserStats:
    """Estatísticas do usuário."""
    reset_monthly_counter_if_needed(user, db)
    limits = PLAN_LIMITS.get(user.plan, PLAN_LIMITS[Plan.FREE])
    total_videos = db.query(VideoTask).filter(VideoTask.user_id == user.id).count()
    return UserStats(
        total_videos=total_videos,
        videos_this_month=user.videos_used_this_month,
        videos_limit=limits["videos_per_month"],
        plan=user.plan,
    )
