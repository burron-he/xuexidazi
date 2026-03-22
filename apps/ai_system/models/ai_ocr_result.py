from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, Numeric, String
from sqlalchemy.sql import func

from apps.ai_system.models.base import Base


class AiOcrResult(Base):
    __tablename__ = "ocr_result"
    __table_args__ = {"schema": "edu_ai"}

    id = Column(BigInteger, primary_key=True)
    task_id = Column(BigInteger, ForeignKey("edu_ai.document_task.id"), nullable=False)
    file_id = Column(BigInteger, ForeignKey("edu_ai.document_file.id"), nullable=False)
    provider_call_id = Column(BigInteger, ForeignKey("edu_ai.provider_call_log.id"), nullable=False)
    result_type = Column(String(32), nullable=False)
    result_status = Column(String(32), nullable=False)
    confidence_score = Column(Numeric(6, 2))
    raw_result_object_id = Column(BigInteger, ForeignKey("edu_ai.storage_object.id"))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
