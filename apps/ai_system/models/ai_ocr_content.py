from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func

from apps.ai_system.models.base import Base


class AiOcrContent(Base):
    __tablename__ = "ocr_content"
    __table_args__ = {"schema": "edu_ai"}

    id = Column(BigInteger, primary_key=True)
    ocr_result_id = Column(BigInteger, ForeignKey("edu_ai.ocr_result.id"), nullable=False)
    task_id = Column(BigInteger, ForeignKey("edu_ai.document_task.id"), nullable=False)
    file_id = Column(BigInteger, ForeignKey("edu_ai.document_file.id"), nullable=False)
    layout_block_id = Column(BigInteger, ForeignKey("edu_ai.layout_block.id"))
    line_no = Column(Integer, nullable=False)
    content_type = Column(String(32), nullable=False, default="text")
    text_content = Column(Text)
    latex_content = Column(Text)
    bbox_json = Column(JSONB)
    confidence_score = Column(Numeric(6, 2))
    extra_json = Column(JSONB)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
