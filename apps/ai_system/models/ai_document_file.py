from sqlalchemy import BigInteger, Column, DateTime, Integer, String, ForeignKey
from sqlalchemy.sql import func

from apps.ai_system.models.base import Base


class AiDocumentFile(Base):
    __tablename__ = "document_file"
    __table_args__ = {"schema": "edu_ai"}

    id = Column(BigInteger, primary_key=True)
    task_id = Column(BigInteger, ForeignKey("edu_ai.document_task.id"), nullable=False)
    file_no = Column(String(32), nullable=False)
    page_no = Column(Integer, nullable=False)
    original_object_id = Column(BigInteger, ForeignKey("edu_ai.storage_object.id"), nullable=False)
    mime_type = Column(String(128))
    width = Column(Integer)
    height = Column(Integer)
    size_bytes = Column(BigInteger)
    checksum_sha256 = Column(String(128))
    upload_status = Column(String(32), nullable=False, default="uploaded")
    created_at = Column(DateTime(timezone=True), server_default=func.now())
