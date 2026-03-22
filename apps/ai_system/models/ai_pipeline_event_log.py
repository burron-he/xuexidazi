from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func

from apps.ai_system.models.base import Base


class AiPipelineEventLog(Base):
    __tablename__ = "pipeline_event_log"
    __table_args__ = {"schema": "edu_ai"}

    id = Column(BigInteger, primary_key=True)
    task_id = Column(BigInteger, ForeignKey("edu_ai.document_task.id"), nullable=False)
    file_id = Column(BigInteger, ForeignKey("edu_ai.document_file.id"))
    stage_name = Column(String(64), nullable=False)
    event_type = Column(String(32), nullable=False)
    event_status = Column(String(32), nullable=False)
    message = Column(Text)
    related_table_name = Column(String(128))
    related_record_id = Column(BigInteger)
    payload_json = Column(JSONB)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
