from sqlalchemy import BigInteger, Boolean, Column, DateTime, String
from sqlalchemy.sql import func

from apps.ai_system.models.base import Base


class AiStorageObject(Base):
    __tablename__ = "storage_object"
    __table_args__ = {"schema": "edu_ai"}

    id = Column(BigInteger, primary_key=True)
    object_type = Column(String(64), nullable=False)
    storage_provider = Column(String(32), nullable=False)
    bucket_name = Column(String(128), nullable=False)
    object_key = Column(String(512), nullable=False)
    file_name = Column(String(256))
    content_type = Column(String(128))
    size_bytes = Column(BigInteger)
    etag = Column(String(128))
    checksum_sha256 = Column(String(128))
    is_deleted = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
