from sqlalchemy import BigInteger, Column, Date, DateTime, Integer, UniqueConstraint
from sqlalchemy.sql import func

from apps.ai_system.models.base import Base


class StudentSignInRecord(Base):
    __tablename__ = "sign_in_record"
    __table_args__ = (
        UniqueConstraint("student_id", "sign_date", name="uq_sign_in_student_date"),
        {"schema": "edu_points"},
    )

    id = Column(BigInteger, primary_key=True)
    student_id = Column(BigInteger, nullable=False)
    sign_date = Column(Date, nullable=False)
    points_awarded = Column(Integer, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
