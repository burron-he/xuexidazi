from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from apps.ai_system.core.database import SessionLocal
from apps.ai_system.schemas.ai_feedback import AiFeedbackCreateRequest, AiFeedbackCreateResponse
from apps.ai_system.services.ai_feedback_service import AiFeedbackService


router = APIRouter()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.post("/feedback", response_model=AiFeedbackCreateResponse)
def create_feedback(payload: AiFeedbackCreateRequest, db: Session = Depends(get_db)):
    service = AiFeedbackService(db)
    row = service.create_feedback(
        task_id=payload.task_id,
        file_id=payload.file_id,
        section_id=payload.section_id,
        feedback_type=payload.feedback_type,
        feedback_text=payload.feedback_text,
        related_object_id=payload.related_object_id,
    )
    db.commit()
    return AiFeedbackCreateResponse(id=row.id, task_id=row.task_id, feedback_type=row.feedback_type)


@router.get("/textbook-tasks/{task_id}/feedback")
def list_feedback(task_id: int, limit: int = 100, db: Session = Depends(get_db)):
    service = AiFeedbackService(db)
    return {"task_id": task_id, "items": service.list_feedbacks(task_id, limit=limit)}
