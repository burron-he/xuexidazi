from sqlalchemy import BigInteger, Boolean, Column, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.sql import func

from apps.ai_system.models.base import Base


class AiProviderCallLog(Base):
    __tablename__ = "provider_call_log"
    __table_args__ = {"schema": "edu_ai"}

    id = Column(BigInteger, primary_key=True)
    task_id = Column(BigInteger, ForeignKey("edu_ai.document_task.id"), nullable=False)
    file_id = Column(BigInteger, ForeignKey("edu_ai.document_file.id"))
    stage_name = Column(String(64), nullable=False)
    provider_name = Column(String(32), nullable=False)
    api_name = Column(String(128), nullable=False)
    request_object_id = Column(BigInteger, ForeignKey("edu_ai.storage_object.id"))
    response_object_id = Column(BigInteger, ForeignKey("edu_ai.storage_object.id"))
    provider_request_id = Column(String(128))
    http_status = Column(Integer)
    success_flag = Column(Boolean, nullable=False, default=False)
    latency_ms = Column(Integer)
    input_tokens = Column(Integer)
    output_tokens = Column(Integer)
    cost_amount = Column(Numeric(18, 6))
    currency = Column(String(16), default="CNY")
    error_code = Column(String(128))
    error_message = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
