from __future__ import annotations

from sqlalchemy.orm import Session

from apps.ai_system.models.ai_config import AiConfig


class AiConfigRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_key(self, config_key: str) -> AiConfig | None:
        return (
            self.db.query(AiConfig)
            .filter(AiConfig.config_key == config_key)
            .one_or_none()
        )

    def upsert(self, config_key: str, config_value: dict, updated_by: int | None) -> AiConfig:
        row = self.get_by_key(config_key)
        if row is None:
            row = AiConfig(
                config_key=config_key,
                config_value=config_value,
                updated_by=updated_by,
            )
            self.db.add(row)
        else:
            row.config_value = config_value
            row.updated_by = updated_by
        self.db.flush()
        return row
