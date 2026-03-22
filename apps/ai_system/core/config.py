try:
    from pydantic_settings import BaseSettings
except ImportError:  # pragma: no cover - keep compatibility with Pydantic v1 envs
    from pydantic import BaseSettings


class Settings(BaseSettings):
    app_env: str = "dev"
    app_port: int = 8000

    postgres_dsn: str
    redis_url: str = "redis://localhost:6379/0"

    oss_endpoint: str
    oss_access_key_id: str
    oss_access_key_secret: str
    oss_bucket: str = "xuexidazi"

    ai_config_default_source: str = "db"
    ai_provider_config_path: str = "config/ai_providers.json"

    class Config:
        env_prefix = ""
        case_sensitive = False
        env_file = ".env"


settings = Settings()
