from sqlalchemy import BigInteger, Column, DateTime, Index, Integer, String, Text
from sqlalchemy.sql import func

from apps.ai_system.models.base import Base


class TeacherSessionMeta(Base):
    __tablename__ = "teacher_session_meta"
    __table_args__ = (
        Index("idx_teacher_session_meta_teacher_time", "teacher_id", "created_at"),
        Index("idx_teacher_session_meta_session", "session_id", unique=True),
        Index("idx_teacher_session_meta_reservation", "reservation_id", unique=True),
        {"schema": "edu_core"},
    )

    id = Column(BigInteger, primary_key=True)
    teacher_id = Column(BigInteger, nullable=False)
    session_id = Column(BigInteger, nullable=False)
    reservation_id = Column(BigInteger, nullable=False)
    student_phone = Column(String(32))
    reward_points = Column(Integer)
    teacher_message = Column(Text)
    settlement_status = Column(String(32), nullable=False, default="NOT_SETTLED")
    settlement_idempotency_key = Column(String(128))
    settled_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
