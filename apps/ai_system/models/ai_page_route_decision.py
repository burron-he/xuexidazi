from sqlalchemy import BigInteger, Boolean, Column, DateTime, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func

from apps.ai_system.models.base import Base


class AiPageRouteDecision(Base):
    __tablename__ = "page_route_decision"
    __table_args__ = {"schema": "edu_ai"}

    id = Column(BigInteger, primary_key=True)
    task_id = Column(BigInteger, ForeignKey("edu_ai.document_task.id"), nullable=False)
    file_id = Column(BigInteger, ForeignKey("edu_ai.document_file.id"), nullable=False)
    preprocess_id = Column(BigInteger, ForeignKey("edu_ai.preprocess_record.id"), nullable=False)
    page_type = Column(String(32), nullable=False)
    is_critical_page = Column(Boolean, nullable=False, default=False)
    critical_reason = Column(Text)
    layout_provider = Column(String(32))
    ocr_provider_primary = Column(String(32))
    ocr_provider_fallback = Column(String(32))
    need_formula = Column(Boolean, nullable=False, default=False)
    need_handwriting = Column(Boolean, nullable=False, default=False)
    need_table = Column(Boolean, nullable=False, default=False)
    route_status = Column(String(32), nullable=False, default="decided")
    route_reason_json = Column(JSONB)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
