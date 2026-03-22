from sqlalchemy import BigInteger, Boolean, Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.sql import func

from apps.ai_system.models.base import Base


class AiRetryControl(Base):
    __tablename__ = "retry_control"
    __table_args__ = {"schema": "edu_ai"}

    id = Column(BigInteger, primary_key=True)
    task_id = Column(BigInteger, ForeignKey("edu_ai.document_task.id"), nullable=False)
    section_id = Column(BigInteger, ForeignKey("edu_ai.document_section.id"))
    module_name = Column(String(32), nullable=False)
    current_retry_count = Column(Integer, nullable=False, default=0)
    max_retry_count = Column(Integer, nullable=False, default=1)
    last_review_decision = Column(String(32))
    last_rollback_target = Column(String(32))
    last_retry_reason = Column(Text)
    allow_retry = Column(Boolean, nullable=False, default=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    created_at = Column(DateTime(timezone=True), server_default=func.now())
