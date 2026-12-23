# ClipForge IA — Gerenciamento de tarefas de vídeo
import uuid
import time
from typing import Optional, Dict, Any
from sqlalchemy.orm import Session
from .models import User, VideoTask, TaskStatus, Plan
from .schemas import VideoTaskCreate, VideoTaskResponse, UserStats
from .config import settings
from . import credits_service


PLAN_LIMITS = {
    Plan.FREE: {"videos_per_month": 5, "max_duration": 60},
    Plan.STARTER: {"videos_per_month": 30, "max_duration": 120},
    Plan.PRO: {"videos_per_month": 100, "max_duration": 300},
    Plan.BUSINESS: {"videos_per_month": -1, "max_duration": 600},
}


def reset_monthly_counter_if_needed(user: User, db: Session) -> None:
    """Reset the monthly video counter if a new month has started."""
    now = time.time()
    month_start = user.month_started_at.timestamp() if user.month_started_at else 0
    # Simple check: if current month differs from stored month, reset
    from datetime import datetime, timezone
    now_dt = datetime.now(timezone.utc)
    stored_dt = user.month_started_at.replace(tzinfo=timezone.utc) if user.month_started_at else None
    if stored_dt is None or (now_dt.year, now_dt.month) != (stored_dt.year, stored_dt.month):
        user.videos_used_this_month = 0
        user.month_started_at = now_dt
        db.commit()


def can_create_video(user: User, db: Session) -> tuple[bool, Optional[str]]:
    """Check if the user can create a new video based on their plan limits."""
    reset_monthly_counter_if_needed(user, db)
    limits = PLAN_LIMITS.get(user.plan, PLAN_LIMITS[Plan.FREE])

    if limits["videos_per_month"] == -1:
        return True, None  # unlimited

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
    """Create a new video generation task for the user."""
    allowed, reason = can_create_video(user, db)
    if not allowed:
        raise ValueError(reason)

    # Verificar créditos
    can_afford, credit_error = credits_service.can_afford_video(db, user)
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

    # Consumir créditos (plano Business é ilimitado)
    if user.plan != Plan.BUSINESS:
        cost = credits_service.get_video_cost_credits(user.plan)
        success, error = credits_service.consume_credits(
            db,
            user.id,
            cost,
            description=f"Geração de vídeo: {data.video_subject or 'sem título'}",
            reference_id=task_id,
        )
        if not success:
            # Reverter a tarefa se não houver créditos (não deveria acontecer pois já verificamos)
            db.delete(video_task)
            db.commit()
            raise ValueError(error or "Créditos insuficientes")

    db.commit()
    db.refresh(video_task)
    return video_task


def get_video_task(db: Session, task_id: str, user_id: int) -> Optional[VideoTask]:
    """Get a video task by ID, ensuring it belongs to the user."""
    return (
        db.query(VideoTask)
        .filter(VideoTask.task_id == task_id, VideoTask.user_id == user_id)
        .first()
    )


def list_user_videos(db: Session, user_id: int) -> list[VideoTask]:
    """List all video tasks for a user, newest first."""
    return (
        db.query(VideoTask)
        .filter(VideoTask.user_id == user_id)
        .order_by(VideoTask.created_at.desc())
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
    """Update the status of a video task (called by the worker)."""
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
        from datetime import datetime, timezone
        task.completed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(task)
    return task


def get_user_stats(db: Session, user: User) -> UserStats:
    """Get statistics for the current user."""
    reset_monthly_counter_if_needed(user, db)
    limits = PLAN_LIMITS.get(user.plan, PLAN_LIMITS[Plan.FREE])

    total_videos = (
        db.query(VideoTask).filter(VideoTask.user_id == user.id).count()
    )

    return UserStats(
        total_videos=total_videos,
        videos_this_month=user.videos_used_this_month,
        videos_limit=limits["videos_per_month"],
        plan=user.plan,
    )