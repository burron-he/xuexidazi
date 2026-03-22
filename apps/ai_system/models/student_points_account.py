from sqlalchemy import BigInteger, Column, DateTime, Integer
from sqlalchemy.sql import func

from apps.ai_system.models.base import Base


class StudentPointsAccount(Base):
    __tablename__ = "points_account"
    __table_args__ = {"schema": "edu_points"}

    student_id = Column(BigInteger, primary_key=True)
    balance = Column(Integer, nullable=False, default=0)
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
