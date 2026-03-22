from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, Integer, Numeric, String
from sqlalchemy.sql import func

from apps.ai_system.models.base import Base


class AiExplanationResult(Base):
    __tablename__ = "explanation_result"
    __table_args__ = {"schema": "edu_ai"}

    id = Column(BigInteger, primary_key=True)
    task_id = Column(BigInteger, ForeignKey("edu_ai.document_task.id"), nullable=False)
    section_id = Column(BigInteger, ForeignKey("edu_ai.document_section.id"), nullable=False)
    provider_call_id = Column(BigInteger, ForeignKey("edu_ai.provider_call_log.id"), nullable=False)
    model_name = Column(String(64), nullable=False)
    version_no = Column(Integer, nullable=False, default=1)
    audience_type = Column(String(32), nullable=False, default="beginner")
    result_status = Column(String(32), nullable=False)
    outline_object_id = Column(BigInteger, ForeignKey("edu_ai.storage_object.id"))
    content_object_id = Column(BigInteger, ForeignKey("edu_ai.storage_object.id"))
    quality_score = Column(Numeric(6, 2))
    review_status = Column(String(32), nullable=False, default="pending")
    retry_count = Column(Integer, nullable=False, default=0)
    last_review_decision = Column(String(32))
    last_rollback_target = Column(String(32))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
