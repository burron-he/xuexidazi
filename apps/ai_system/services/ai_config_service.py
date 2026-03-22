from __future__ import annotations

from sqlalchemy.orm import Session

from apps.ai_system.repositories.ai_config_repo import AiConfigRepository


class AiConfigService:
    def __init__(self, db: Session) -> None:
        self.repo = AiConfigRepository(db)

    def get_config(self, config_key: str):
        return self.repo.get_by_key(config_key)

    def update_config(self, config_key: str, config_value: dict, updated_by: int | None):
        return self.repo.upsert(config_key, config_value, updated_by)
