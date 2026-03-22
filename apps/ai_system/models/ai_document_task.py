from sqlalchemy import BigInteger, Column, DateTime, Integer, String
from sqlalchemy.sql import func

from apps.ai_system.models.base import Base


class AiDocumentTask(Base):
    __tablename__ = "document_task"
    __table_args__ = {"schema": "edu_ai"}

    id = Column(BigInteger, primary_key=True)
    task_no = Column(String(64), nullable=False, unique=True)
    user_id = Column(BigInteger)
    source_type = Column(String(32), nullable=False, default="photo")
    scene_type = Column(String(32), nullable=False, default="textbook")
    file_count = Column(Integer, nullable=False, default=0)
    current_status = Column(String(32), nullable=False, default="created")
    preprocess_status = Column(String(32), nullable=False, default="pending")
    ocr_status = Column(String(32), nullable=False, default="pending")
    struct_status = Column(String(32), nullable=False, default="pending")
    llm_status = Column(String(32), nullable=False, default="pending")
    review_status = Column(String(32), nullable=False, default="pending")
    final_status = Column(String(32), nullable=False, default="pending")
    fail_stage = Column(String(64))
    fail_code = Column(String(64))
    fail_reason = Column(String)
    started_at = Column(DateTime(timezone=True))
    finished_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
