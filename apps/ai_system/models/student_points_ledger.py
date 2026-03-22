from sqlalchemy import BigInteger, Column, DateTime, Index, Integer, String, Text
from sqlalchemy.sql import func

from apps.ai_system.models.base import Base


class StudentPointsLedger(Base):
    __tablename__ = "points_ledger"
    __table_args__ = (
        Index("idx_points_ledger_student_time", "student_id", "occurred_at"),
        {"schema": "edu_points"},
    )

    id = Column(BigInteger, primary_key=True)
    student_id = Column(BigInteger, nullable=False)
    event_type = Column(String(32), nullable=False)
    delta = Column(Integer, nullable=False)
    balance_after = Column(Integer, nullable=False)
    remark = Column(Text)
    occurred_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
