# ClipForge IA — Processamento em Lote (CSV)
import csv
import io
import uuid
from typing import List, Optional

from fastapi import HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

import credits_service
import tasks as task_service
from models import User
from schemas import VideoTaskCreate

MAX_BATCH_ROWS = 100
MAX_BATCH_BYTES = 1_000_000  # 1 MB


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
    """Processa um CSV com múltiplos roteiros.

    Formato esperado:
    video_subject,video_script,aspect_ratio,watermark_url
    """
    if not file_content:
        raise HTTPException(status_code=400, detail="Arquivo vazio")
    if len(file_content) > MAX_BATCH_BYTES:
        raise HTTPException(status_code=413, detail="Arquivo muito grande (máximo 1 MB)")

    try:
        text = file_content.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            text = file_content.decode("latin-1")
        except UnicodeDecodeError:
            raise HTTPException(
                status_code=400, detail="Codificação de arquivo não suportada"
            )

    reader = csv.DictReader(io.StringIO(text))
    if not {"video_subject"}.issubset(set(reader.fieldnames or [])):
        raise HTTPException(
            status_code=400, detail="CSV deve conter a coluna: video_subject"
        )

    rows = list(reader)
    if not rows:
        raise HTTPException(status_code=400, detail="CSV sem linhas para processar")
    if len(rows) > MAX_BATCH_ROWS:
        raise HTTPException(
            status_code=400,
            detail=f"Limite de {MAX_BATCH_ROWS} linhas por lote excedido",
        )

    batch_id = str(uuid.uuid4())
    results: List[BatchVideoResult] = []
    succeeded = 0
    failed = 0

    for index, row in enumerate(rows, start=1):
        subject = (row.get("video_subject") or "").strip()[:500]
        if not subject:
            results.append(
                BatchVideoResult(
                    index=index,
                    task_id=None,
                    status="failed",
                    error="video_subject não pode ser vazio",
                )
            )
            failed += 1
            continue

        allowed, reason = task_service.can_create_video(current_user, db)
        if not allowed:
            results.append(
                BatchVideoResult(
                    index=index,
                    task_id=None,
                    status="failed",
                    error=reason or "Limite atingido",
                )
            )
            failed += 1
            continue

        can_afford, credit_error = credits_service.can_afford_video(db, current_user)
        if not can_afford:
            results.append(
                BatchVideoResult(
                    index=index,
                    task_id=None,
                    status="failed",
                    error=credit_error or "Créditos insuficientes",
                )
            )
            failed += 1
            continue

        aspect_ratio = (row.get("aspect_ratio") or "9:16").strip()
        if aspect_ratio not in ("9:16", "16:9", "1:1"):
            aspect_ratio = "9:16"

        try:
            video_task = task_service.create_video_task(
                db,
                current_user,
                VideoTaskCreate(
                    video_subject=subject,
                    video_script=(row.get("video_script") or "").strip()[:20000] or None,
                    aspect_ratio=aspect_ratio,
                    watermark_url=(row.get("watermark_url") or "").strip()[:1000] or None,
                ),
            )
            results.append(
                BatchVideoResult(index=index, task_id=video_task.task_id, status="pending")
            )
            succeeded += 1
        except Exception as exc:  # noqa: BLE001 - erro por linha não interrompe o lote
            db.rollback()
            results.append(
                BatchVideoResult(
                    index=index, task_id=None, status="failed", error=str(exc)
                )
            )
            failed += 1

    return BatchProcessResponse(
        batch_id=batch_id,
        total=len(results),
        succeeded=succeeded,
        failed=failed,
        results=results,
    )
