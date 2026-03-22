from sqlalchemy import BigInteger, Column, Date, DateTime, Integer, String, Text
from sqlalchemy.sql import func

from apps.ai_system.models.base import Base


class AiContentGateRuleSuggestion(Base):
    __tablename__ = "content_gate_rule_suggestion"
    __table_args__ = {"schema": "edu_ai"}

    id = Column(BigInteger, primary_key=True)
    suggestion_date = Column(Date, nullable=False)
    rule_type = Column(String(32), nullable=False)  # whitelist | blacklist
    token = Column(String(255), nullable=False)
    frequency = Column(Integer, nullable=False, default=0)
    sample_text = Column(Text)
    status = Column(String(32), nullable=False, default="pending")  # pending | approved | rejected
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
