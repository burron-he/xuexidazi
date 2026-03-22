from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from apps.ai_system.models.ai_user_feedback import AiUserFeedback


class AiFeedbackService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create_feedback(
        self,
        task_id: int,
        feedback_type: str,
        feedback_text: str | None = None,
        file_id: int | None = None,
        section_id: int | None = None,
        related_object_id: int | None = None,
    ) -> AiUserFeedback:
        row = AiUserFeedback(
            task_id=task_id,
            file_id=file_id,
            section_id=section_id,
            feedback_type=feedback_type,
            feedback_text=feedback_text,
            related_object_id=related_object_id,
        )
        self.db.add(row)
        self.db.flush()
        return row

    def list_feedbacks(self, task_id: int, limit: int = 100) -> list[dict[str, Any]]:
        rows = (
            self.db.query(AiUserFeedback)
            .filter(AiUserFeedback.task_id == task_id)
            .order_by(AiUserFeedback.id.desc())
            .limit(limit)
            .all()
        )
        return [
            {
                "id": row.id,
                "task_id": row.task_id,
                "file_id": row.file_id,
                "section_id": row.section_id,
                "feedback_type": row.feedback_type,
                "feedback_text": row.feedback_text,
                "related_object_id": row.related_object_id,
                "created_at": row.created_at.isoformat() if row.created_at else None,
            }
            for row in rows
        ]
