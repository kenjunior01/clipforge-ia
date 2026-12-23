# ClipForge IA — Gerenciamento de tarefas de vídeo
import uuid
from typing import Optional

from sqlalchemy.orm import Session

from catalog import PLAN_CATALOG
from credits_service import can_afford_video, consume_credits, get_video_cost_credits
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


def create_video_task(
    db: Session,
    user: User,
    data: VideoTaskCreate,
) -> VideoTask:
    """Cria uma tarefa de geração de vídeo, cobrando cota e créditos atomicamente."""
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
        title=data.video_subject or "Vídeo sem título",
        script=data.video_script,
        video_subject=data.video_subject,
        aspect_ratio=data.aspect_ratio,
        watermark_url=data.watermark_url,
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
            description=f"Geração de vídeo: {data.video_subject or 'sem título'}",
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
    task.status = status
    if progress is not None:
        task.progress = progress
    if video_url is not None:
        task.video_url = video_url
    if error_message is not None:
        task.error_message = error_message
    if status == TaskStatus.COMPLETED:
        task.completed_at = utcnow()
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
