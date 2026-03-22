from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, String, Text
from sqlalchemy.sql import func

from apps.ai_system.models.base import Base


class AiUserFeedback(Base):
    __tablename__ = "user_feedback"
    __table_args__ = {"schema": "edu_ai"}

    id = Column(BigInteger, primary_key=True)
    task_id = Column(BigInteger, ForeignKey("edu_ai.document_task.id"), nullable=False)
    file_id = Column(BigInteger, ForeignKey("edu_ai.document_file.id"))
    section_id = Column(BigInteger, ForeignKey("edu_ai.document_section.id"))
    feedback_type = Column(String(32), nullable=False)
    feedback_text = Column(Text)
    related_object_id = Column(BigInteger, ForeignKey("edu_ai.storage_object.id"))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
