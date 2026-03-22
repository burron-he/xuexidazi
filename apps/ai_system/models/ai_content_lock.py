from sqlalchemy import BigInteger, Column, DateTime, String, Text
from sqlalchemy.sql import func

from apps.ai_system.models.base import Base


class AiContentLock(Base):
    __tablename__ = "content_lock"
    __table_args__ = {"schema": "edu_ai"}

    id = Column(BigInteger, primary_key=True)
    target_type = Column(String(32), nullable=False)
    target_id = Column(BigInteger, nullable=False)
    locked_by = Column(BigInteger, nullable=False)
    locked_at = Column(DateTime(timezone=True), server_default=func.now())
    expires_at = Column(DateTime(timezone=True))
    lock_reason = Column(Text)
    lock_status = Column(String(32), nullable=False, default="locked")
    unlocked_by = Column(BigInteger)
    unlocked_at = Column(DateTime(timezone=True))
    unlock_reason = Column(Text)
