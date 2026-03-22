from sqlalchemy import BigInteger, Boolean, Column, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func

from apps.ai_system.models.base import Base


class AiPreprocessRecord(Base):
    __tablename__ = "preprocess_record"
    __table_args__ = {"schema": "edu_ai"}

    id = Column(BigInteger, primary_key=True)
    task_id = Column(BigInteger, ForeignKey("edu_ai.document_task.id"), nullable=False)
    file_id = Column(BigInteger, ForeignKey("edu_ai.document_file.id"), nullable=False)
    attempt_no = Column(Integer, nullable=False, default=1)
    processor_version = Column(String(64))
    preprocess_status = Column(String(32), nullable=False)
    allow_ocr = Column(Boolean, nullable=False, default=False)
    quality_score = Column(Numeric(6, 2))
    blur_score = Column(Numeric(6, 2))
    shadow_score = Column(Numeric(6, 2))
    skew_angle = Column(Numeric(8, 3))
    crop_box_json = Column(JSONB)
    reject_reason_code = Column(String(64))
    reject_reason_text = Column(Text)
    preprocessed_object_id = Column(BigInteger, ForeignKey("edu_ai.storage_object.id"))
    debug_object_id = Column(BigInteger, ForeignKey("edu_ai.storage_object.id"))
    detail_json = Column(JSONB)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
