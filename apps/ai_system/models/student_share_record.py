from sqlalchemy import BigInteger, Column, DateTime, String
from sqlalchemy.sql import func

from apps.ai_system.models.base import Base


class StudentShareRecord(Base):
    __tablename__ = "student_share_record"
    __table_args__ = {"schema": "edu_core"}

    id = Column(BigInteger, primary_key=True)
    student_id = Column(BigInteger, nullable=False)
    target_type = Column(String(32), nullable=False)
    target_id = Column(String(64), nullable=False)
    target_phone = Column(String(32))
    source_page = Column(String(64))
    shared_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
