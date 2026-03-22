from sqlalchemy import BigInteger, Column, DateTime, Index, String, UniqueConstraint
from sqlalchemy.sql import func

from apps.ai_system.models.base import Base


class StudentReservation(Base):
    __tablename__ = "student_reservation"
    __table_args__ = (
        Index("idx_student_reservation_student_status", "student_id", "status"),
        Index("idx_student_reservation_session", "session_id"),
        UniqueConstraint("student_id", "session_id", "status", name="uq_student_session_reserved"),
        {"schema": "edu_core"},
    )

    id = Column(BigInteger, primary_key=True)
    student_id = Column(BigInteger, nullable=False)
    session_id = Column(BigInteger, nullable=False)
    status = Column(String(32), nullable=False, default="RESERVED")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    cancelled_at = Column(DateTime(timezone=True))
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
