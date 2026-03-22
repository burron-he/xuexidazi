from __future__ import annotations

import hashlib
import random
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from apps.ai_system.core.config import settings
from apps.ai_system.core.database import SessionLocal
from apps.ai_system.models.ai_document_file import AiDocumentFile
from apps.ai_system.models.ai_document_task import AiDocumentTask
from apps.ai_system.models.ai_preprocess_record import AiPreprocessRecord
from apps.ai_system.models.ai_storage_object import AiStorageObject
from apps.ai_system.services.image_compress_service import compress_image_if_needed
from apps.ai_system.schemas.ai_task import (
    AiTextbookTaskCreateRequest,
    AiTextbookTaskCreateResponse,
    AiTextbookTaskStatusResponse,
    AiTaskFileResponse,
    AiTaskFileStatus,
)


router = APIRouter()

MAX_UPLOAD_FILES = 15
MAX_IMAGE_SIZE_BYTES = 10 * 1024 * 1024
MAX_TOTAL_UPLOAD_SIZE_BYTES = 30 * 1024 * 1024
UPLOAD_CHUNK_SIZE = 1024 * 1024
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".tif", ".tiff"}
AUTO_COMPRESS_TRIGGER_BYTES = 1 * 1024 * 1024
AUTO_COMPRESS_TARGET_BYTES = 1 * 1024 * 1024


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def generate_task_no() -> str:
    now = datetime.now()
    ts = now.strftime("%Y%m%d%H%M%S%f")
    suffix = random.randint(100, 999)
    return f"TASK{ts}{suffix}"


def build_object_key(task_no: str, file_no: str, file_name: str) -> str:
    now = datetime.now()
    date_path = now.strftime("%Y/%m/%d")
    return f"edu-ai-raw/{settings.app_env}/{date_path}/{task_no}/{file_no}/raw/{file_name}"


def build_local_upload_path(task_no: str, file_no: str, file_name: str) -> Path:
    safe_name = file_name.replace("/", "_").replace("\\", "_")
    return Path("/tmp/ai_uploads") / task_no / file_no / safe_name


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fp:
        while True:
            chunk = fp.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def create_task_records(
    db: Session,
    user_id: int | None,
    scene_type: str,
    files: list[dict],
    task_no: str | None = None,
) -> AiTextbookTaskCreateResponse:
    task_no = task_no or generate_task_no()
    task = AiDocumentTask(
        task_no=task_no,
        user_id=user_id,
        scene_type=scene_type,
        file_count=len(files),
        current_status="created",
    )
    db.add(task)
    db.flush()

    files_response: list[AiTaskFileResponse] = []
    for idx, item in enumerate(files, start=1):
        file_no = f"F{idx:03d}"
        storage = AiStorageObject(
            object_type="raw_image",
            storage_provider=item.get("storage_provider", "aliyun_oss"),
            bucket_name=item.get("bucket_name", settings.oss_bucket),
            object_key=item["object_key"],
            file_name=item.get("file_name"),
            content_type=item.get("content_type"),
            size_bytes=item.get("size_bytes"),
            checksum_sha256=item.get("checksum_sha256"),
        )
        db.add(storage)
        db.flush()

        doc_file = AiDocumentFile(
            task_id=task.id,
            file_no=file_no,
            page_no=idx,
            original_object_id=storage.id,
            mime_type=item.get("content_type"),
            size_bytes=item.get("size_bytes"),
            checksum_sha256=item.get("checksum_sha256"),
            upload_status="uploaded",
        )
        db.add(doc_file)
        db.flush()

        files_response.append(
            AiTaskFileResponse(
                file_id=doc_file.id,
                file_no=file_no,
                page_no=idx,
                upload_status=doc_file.upload_status,
            )
        )

    db.commit()
    return AiTextbookTaskCreateResponse(
        task_id=task.id,
        task_no=task.task_no,
        current_status=task.current_status,
        file_count=task.file_count,
        files=files_response,
    )


@router.post("/textbook-tasks", response_model=AiTextbookTaskCreateResponse)
def create_textbook_task(payload: AiTextbookTaskCreateRequest, db: Session = Depends(get_db)):
    if not payload.files:
        raise HTTPException(status_code=400, detail="files required")

    task_no = generate_task_no()
    files = []
    for idx, item in enumerate(payload.files, start=1):
        file_no = f"F{idx:03d}"
        files.append(
            {
                "object_key": build_object_key(task_no, file_no, item.file_name),
                "file_name": item.file_name,
                "content_type": item.content_type,
                "size_bytes": item.size_bytes,
                "storage_provider": "aliyun_oss",
                "bucket_name": settings.oss_bucket,
            }
        )
    # Reuse shared persistence flow for metadata uploads and real file uploads.
    return create_task_records(
        db=db,
        user_id=payload.user_id,
        scene_type=payload.scene_type,
        files=files,
        task_no=task_no,
    )


@router.post("/textbook-tasks/upload-files", response_model=AiTextbookTaskCreateResponse)
async def upload_textbook_files(
    files: list[UploadFile] = File(...),
    user_id: Optional[int] = Form(default=None),
    scene_type: str = Form(default="textbook"),
    db: Session = Depends(get_db),
):
    if not files:
        raise HTTPException(status_code=400, detail="files required")
    if len(files) > MAX_UPLOAD_FILES:
        raise HTTPException(status_code=400, detail=f"最多只能上传{MAX_UPLOAD_FILES}张图片")

    task_no = generate_task_no()
    file_items: list[dict] = []
    total_size = 0
    for idx, file in enumerate(files, start=1):
        content_type = (file.content_type or "").lower()
        filename = file.filename or f"file-{idx}"
        suffix = Path(filename).suffix.lower()
        if not content_type.startswith("image/"):
            raise HTTPException(status_code=400, detail=f"仅支持图片格式，文件: {filename}")
        if suffix and suffix not in ALLOWED_IMAGE_EXTENSIONS:
            raise HTTPException(status_code=400, detail=f"图片扩展名不支持，文件: {filename}")
        file_no = f"F{idx:03d}"
        local_path = build_local_upload_path(task_no, file_no, filename or f"{file_no}.jpg")
        local_path.parent.mkdir(parents=True, exist_ok=True)
        file_size = 0
        try:
            with local_path.open("wb") as out:
                while True:
                    chunk = await file.read(UPLOAD_CHUNK_SIZE)
                    if not chunk:
                        break
                    out.write(chunk)
                    file_size += len(chunk)
                    total_size += len(chunk)
                    if file_size > MAX_IMAGE_SIZE_BYTES:
                        raise HTTPException(status_code=400, detail=f"单张图片不能超过{MAX_IMAGE_SIZE_BYTES // (1024 * 1024)}MB")
                    if total_size > MAX_TOTAL_UPLOAD_SIZE_BYTES:
                        raise HTTPException(status_code=400, detail=f"本次上传总大小不能超过{MAX_TOTAL_UPLOAD_SIZE_BYTES // (1024 * 1024)}MB")
        except Exception:
            if local_path.exists():
                local_path.unlink(missing_ok=True)
            raise
        finally:
            await file.close()

        compress_result = compress_image_if_needed(
            path=local_path,
            trigger_size_bytes=AUTO_COMPRESS_TRIGGER_BYTES,
            target_size_bytes=AUTO_COMPRESS_TARGET_BYTES,
        )
        final_path = compress_result.path
        final_size = final_path.stat().st_size if final_path.exists() else file_size
        final_filename = filename
        final_content_type = content_type
        if compress_result.changed:
            final_filename = f"{Path(filename).stem}.jpg"
            final_content_type = "image/jpeg"
        checksum = sha256_file(final_path)

        file_items.append(
            {
                "object_key": str(final_path),
                "file_name": final_filename,
                "content_type": final_content_type,
                "size_bytes": final_size,
                "checksum_sha256": checksum,
                "storage_provider": "local_fs",
                "bucket_name": "local",
            }
        )
    return create_task_records(db=db, user_id=user_id, scene_type=scene_type, files=file_items, task_no=task_no)


@router.get("/textbook-tasks/{task_id}", response_model=AiTextbookTaskStatusResponse)
def get_textbook_task(task_id: int, db: Session = Depends(get_db)):
    task = db.query(AiDocumentTask).filter(AiDocumentTask.id == task_id).one_or_none()
    if task is None:
        raise HTTPException(status_code=404, detail="task not found")

    files = (
        db.query(AiDocumentFile)
        .filter(AiDocumentFile.task_id == task.id)
        .order_by(AiDocumentFile.page_no.asc())
        .all()
    )
    file_ids = [f.id for f in files]
    preprocess_map: dict[int, AiPreprocessRecord] = {}
    if file_ids:
        preprocess_rows = (
            db.query(AiPreprocessRecord)
            .filter(AiPreprocessRecord.file_id.in_(file_ids))
            .order_by(AiPreprocessRecord.file_id.asc(), AiPreprocessRecord.id.desc())
            .all()
        )
        for row in preprocess_rows:
            if row.file_id in preprocess_map:
                continue
            preprocess_map[row.file_id] = row
    file_status_list: list[AiTaskFileStatus] = []
    for f in files:
        pre = preprocess_map.get(f.id)
        file_status_list.append(
            AiTaskFileStatus(
                file_id=f.id,
                page_no=f.page_no,
                preprocess_status=pre.preprocess_status if pre else "pending",
                allow_ocr=pre.allow_ocr if pre else False,
            )
        )

    return AiTextbookTaskStatusResponse(
        task_id=task.id,
        task_no=task.task_no,
        current_status=task.current_status,
        preprocess_status=task.preprocess_status,
        ocr_status=task.ocr_status,
        struct_status=task.struct_status,
        llm_status=task.llm_status,
        review_status=task.review_status,
        final_status=task.final_status,
        fail_stage=task.fail_stage,
        fail_reason=task.fail_reason,
        files=file_status_list,
    )
