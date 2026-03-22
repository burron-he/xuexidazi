from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func

from apps.ai_system.models.base import Base


class AiLayoutBlock(Base):
    __tablename__ = "layout_block"
    __table_args__ = {"schema": "edu_ai"}

    id = Column(BigInteger, primary_key=True)
    layout_result_id = Column(BigInteger, ForeignKey("edu_ai.layout_analysis_result.id"), nullable=False)
    task_id = Column(BigInteger, ForeignKey("edu_ai.document_task.id"), nullable=False)
    file_id = Column(BigInteger, ForeignKey("edu_ai.document_file.id"), nullable=False)
    provider_block_id = Column(String(128))
    parent_block_id = Column(BigInteger, ForeignKey("edu_ai.layout_block.id"))
    block_no = Column(Integer, nullable=False)
    block_type = Column(String(32), nullable=False)
    bbox_json = Column(JSONB, nullable=False)
    reading_order_no = Column(Integer)
    content_preview = Column(Text)
    confidence_score = Column(Numeric(6, 2))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
