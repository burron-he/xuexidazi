from sqlalchemy import BigInteger, Boolean, Column, DateTime, Integer, String, Text
from sqlalchemy.sql import func

from apps.ai_system.models.base import Base


class AiContentGateRule(Base):
    __tablename__ = "content_gate_rule"
    __table_args__ = {"schema": "edu_ai"}

    id = Column(BigInteger, primary_key=True)
    rule_type = Column(String(32), nullable=False)  # whitelist | blacklist
    keyword = Column(String(255), nullable=False)
    weight = Column(Integer, nullable=False, default=1)
    priority = Column(Integer, nullable=False, default=100)
    enabled = Column(Boolean, nullable=False, default=True)
    source = Column(String(32), nullable=False, default="manual")  # manual | suggestion
    note = Column(Text)
    created_by = Column(BigInteger)
    updated_by = Column(BigInteger)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
