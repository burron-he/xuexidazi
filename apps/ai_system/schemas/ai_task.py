from typing import List, Optional

from pydantic import BaseModel, Field


class AiTaskFileCreate(BaseModel):
    file_name: str
    content_type: Optional[str] = None
    size_bytes: Optional[int] = None


class AiTextbookTaskCreateRequest(BaseModel):
    user_id: Optional[int] = None
    scene_type: str = "textbook"
    files: List[AiTaskFileCreate]


class AiTaskFileResponse(BaseModel):
    file_id: int
    file_no: str
    page_no: int
    upload_status: str


class AiTextbookTaskCreateResponse(BaseModel):
    task_id: int
    task_no: str
    current_status: str
    file_count: int
    files: List[AiTaskFileResponse]


class AiTaskFileStatus(BaseModel):
    file_id: int
    page_no: int
    preprocess_status: Optional[str] = None
    allow_ocr: Optional[bool] = None


class AiTextbookTaskStatusResponse(BaseModel):
    task_id: int
    task_no: str
    current_status: str
    preprocess_status: str
    ocr_status: str
    struct_status: str
    llm_status: str
    review_status: str
    final_status: str
    fail_stage: Optional[str] = None
    fail_reason: Optional[str] = None
    files: List[AiTaskFileStatus]
