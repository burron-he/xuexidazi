from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func

from apps.ai_system.models.base import Base


class AiDocumentSection(Base):
    __tablename__ = "document_section"
    __table_args__ = {"schema": "edu_ai"}

    id = Column(BigInteger, primary_key=True)
    task_id = Column(BigInteger, ForeignKey("edu_ai.document_task.id"), nullable=False)
    parent_section_id = Column(BigInteger, ForeignKey("edu_ai.document_section.id"))
    level_no = Column(Integer, nullable=False)
    section_type = Column(String(32), nullable=False)
    title = Column(Text, nullable=False)
    start_page_no = Column(Integer)
    end_page_no = Column(Integer)
    sort_no = Column(Integer, nullable=False)
    source_block_ids_json = Column(JSONB)
    confidence_score = Column(Numeric(6, 2))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
