from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.sql import func

from apps.ai_system.models.base import Base


class AiKnowledgePointResult(Base):
    __tablename__ = "knowledge_point_result"
    __table_args__ = {"schema": "edu_ai"}

    id = Column(BigInteger, primary_key=True)
    task_id = Column(BigInteger, ForeignKey("edu_ai.document_task.id"), nullable=False)
    section_id = Column(BigInteger, ForeignKey("edu_ai.document_section.id"), nullable=False)
    provider_call_id = Column(BigInteger, ForeignKey("edu_ai.provider_call_log.id"), nullable=False)
    model_name = Column(String(64), nullable=False)
    version_no = Column(Integer, nullable=False, default=1)
    result_status = Column(String(32), nullable=False)
    knowledge_point_code = Column(String(128))
    knowledge_point_name = Column(String(256), nullable=False)
    english_words_json = Column(Text)
    importance_level = Column(Integer)
    evidence_text = Column(Text)
    confidence_score = Column(Numeric(6, 2))
    retry_count = Column(Integer, nullable=False, default=0)
    last_review_decision = Column(String(32))
    last_rollback_target = Column(String(32))
    raw_result_object_id = Column(BigInteger, ForeignKey("edu_ai.storage_object.id"))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
