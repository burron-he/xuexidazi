from sqlalchemy import BigInteger, Boolean, Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.sql import func

from apps.ai_system.models.base import Base


class AiApiStageTiming(Base):
    __tablename__ = "api_stage_timing"
    __table_args__ = {"schema": "edu_ai"}

    id = Column(BigInteger, primary_key=True)
    task_id = Column(BigInteger, ForeignKey("edu_ai.document_task.id"), nullable=False)
    file_id = Column(BigInteger, ForeignKey("edu_ai.document_file.id"))
    section_id = Column(BigInteger, ForeignKey("edu_ai.document_section.id"))
    stage_name = Column(String(64), nullable=False)
    process_name = Column(String(64), nullable=False)
    provider_name = Column(String(32), nullable=False)
    interface_name = Column(String(128), nullable=False)
    model_name = Column(String(128))
    provider_request_id = Column(String(128))
    http_status = Column(Integer)
    latency_ms = Column(Integer, nullable=False)
    success_flag = Column(Boolean, nullable=False, default=False)
    error_code = Column(String(128))
    error_message = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
