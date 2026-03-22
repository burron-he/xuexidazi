from typing import Optional

from pydantic import BaseModel


class AiFeedbackCreateRequest(BaseModel):
    task_id: int
    file_id: Optional[int] = None
    section_id: Optional[int] = None
    feedback_type: str
    feedback_text: Optional[str] = None
    related_object_id: Optional[int] = None


class AiFeedbackCreateResponse(BaseModel):
    id: int
    task_id: int
    feedback_type: str
