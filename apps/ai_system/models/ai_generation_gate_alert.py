from sqlalchemy import BigInteger, Boolean, Column, DateTime, ForeignKey, Numeric, String, Text
from sqlalchemy.sql import func

from apps.ai_system.models.base import Base


class AiGenerationGateAlert(Base):
    __tablename__ = "generation_gate_alert"
    __table_args__ = {"schema": "edu_ai"}

    id = Column(BigInteger, primary_key=True)
    task_id = Column(BigInteger, ForeignKey("edu_ai.document_task.id"), nullable=False)
    section_id = Column(BigInteger, ForeignKey("edu_ai.document_section.id"), nullable=False)
    model_name = Column(String(128), nullable=False, default="qwen-plus")
    content_gate_passed = Column(Boolean, nullable=False, default=True)
    generation_supported = Column(Boolean, nullable=False, default=False)
    unsupported_reason = Column(Text)
    unsupported_confidence = Column(Numeric(6, 2))
    raw_result_object_id = Column(BigInteger, ForeignKey("edu_ai.storage_object.id"))
    ocr_excerpt = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
