# ClipForge IA — Processamento em Lote (CSV/Excel)
import csv
import io
import uuid
from typing import List, Optional, Dict, Any
from datetime import datetime, timezone
from pydantic import BaseModel
from sqlalchemy.orm import Session
from fastapi import UploadFile, HTTPException
from .models import User, VideoTask, TaskStatus, Plan
from .schemas import VideoTaskCreate, VideoTaskResponse
from . import credits_service, tasks as task_service


class BatchVideoItem(BaseModel):
    video_subject: Optional[str] = None
    video_script: Optional[str] = None
    aspect_ratio: str = "9:16"
    watermark_url: Optional[str] = None


class BatchVideoResult(BaseModel):
    index: int
    task_id: Optional[str]
    status: str
    error: Optional[str] = None


class BatchProcessResponse(BaseModel):
    batch_id: str
    total: int
    succeeded: int
    failed: int
    results: List[BatchVideoResult]


def process_csv_batch(
    file_content: bytes,
    current_user: User,
    db: Session,
) -> BatchProcessResponse:
    """
    Processa um arquivo CSV com múltiplos roteiros para geração em lote.

    Formato CSV esperado:
    video_subject,video_script,aspect_ratio,watermark_url
    "Minha empresa","Roteiro completo...","9:16","https://logo.com/logo.png"
    """
    batch_id = str(uuid.uuid4())
    results = []
    succeeded = 0
    failed = 0

    try:
        text = file_content.decode("utf-8")
    except UnicodeDecodeError:
        try:
            text = file_content.decode("latin-1")
        except UnicodeDecodeError:
            raise HTTPException(status_code=400, detail="Codificação de arquivo não suportada")

    reader = csv.DictReader(io.StringIO(text))
    required_columns = {"video_subject"}
    if not required_columns.issubset(set(reader.fieldnames or [])):
        raise HTTPException(
            status_code=400,
            detail=f"CSV deve conter a coluna: {', '.join(required_columns)}",
        )

    for index, row in enumerate(reader, start=1):
        subject = (row.get("video_subject") or "").strip()
        if not subject:
            results.append(BatchVideoResult(
                index=index,
                task_id=None,
                status="failed",
                error="video_subject não pode ser vazio",
            ))
            failed += 1
            continue

        # Verificar limites e créditos
        allowed, reason = task_service.can_create_video(current_user, db)
        if not allowed:
            results.append(BatchVideoResult(
                index=index,
                task_id=None,
                status="failed",
                error=reason or "Limite atingido",
            ))
            failed += 1
            continue

        can_afford, credit_error = credits_service.can_afford_video(db, current_user)
        if not can_afford:
            results.append(BatchVideoResult(
                index=index,
                task_id=None,
                status="failed",
                error=credit_error or "Créditos insuficientes",
            ))
            failed += 1
            continue

        # Criar tarefa
        try:
            video_task = task_service.create_video_task(
                db,
                current_user,
                VideoTaskCreate(
                    video_subject=subject,
                    video_script=row.get("video_script") or None,
                    aspect_ratio=row.get("aspect_ratio") or "9:16",
                    watermark_url=row.get("watermark_url") or None,
                ),
            )
            results.append(BatchVideoResult(
                index=index,
                task_id=video_task.task_id,
                status="pending",
            ))
            succeeded += 1
        except Exception as exc:
            results.append(BatchVideoResult(
                index=index,
                task_id=None,
                status="failed",
                error=str(exc),
            ))
            failed += 1

    return BatchProcessResponse(
        batch_id=batch_id,
        total=len(results),
        succeeded=succeeded,
        failed=failed,
        results=results,
    )