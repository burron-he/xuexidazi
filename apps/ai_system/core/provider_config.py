from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from apps.ai_system.core.config import settings


def _mask_secret(value: str | None) -> str | None:
    if not value:
        return value
    if len(value) <= 8:
        return "*" * len(value)
    return f"{value[:4]}***{value[-4:]}"


class ProviderConfig:
    def __init__(self, data: dict[str, Any], config_path: str) -> None:
        self.data = data
        self.config_path = config_path

    @property
    def baidu_ocr(self) -> dict[str, Any]:
        return self.data.get("baidu_ocr", {})

    @property
    def aliyun_ocr(self) -> dict[str, Any]:
        return self.data.get("aliyun_ocr", {})

    @property
    def aliyun_llm(self) -> dict[str, Any]:
        return self.data.get("aliyun_llm", {})

    @property
    def deepseek(self) -> dict[str, Any]:
        return self.data.get("deepseek", {})

    @property
    def oss(self) -> dict[str, Any]:
        return self.data.get("oss", {})

    def masked(self) -> dict[str, Any]:
        return {
            "config_path": self.config_path,
            "baidu_ocr": {
                "app_id": self.baidu_ocr.get("app_id"),
                "api_key": _mask_secret(self.baidu_ocr.get("api_key")),
                "secret_key": _mask_secret(self.baidu_ocr.get("secret_key")),
            },
            "aliyun_ocr": {
                "access_key_id": _mask_secret(self.aliyun_ocr.get("access_key_id")),
                "access_key_secret": _mask_secret(self.aliyun_ocr.get("access_key_secret")),
            },
            "aliyun_llm": {
                "api_key": _mask_secret(self.aliyun_llm.get("api_key")),
            },
            "oss": {
                "endpoint": self.oss.get("endpoint"),
                "bucket": self.oss.get("bucket"),
                "public_domain": self.oss.get("public_domain"),
                "cname_domain": self.oss.get("cname_domain"),
                "internal_endpoint": self.oss.get("internal_endpoint"),
            },
            "deepseek": {
                "api_key": _mask_secret(self.deepseek.get("api_key")),
            },
        }


def load_provider_config() -> ProviderConfig:
    configured = Path(settings.ai_provider_config_path).expanduser()
    candidates = []
    if configured.is_absolute():
        candidates.append(configured)
    else:
        # 1) current working directory
        candidates.append(Path.cwd() / configured)
        # 2) repository root (stable even if uvicorn started in another cwd)
        repo_root = Path(__file__).resolve().parents[3]
        candidates.append(repo_root / configured)
    config_path = next((p for p in candidates if p.exists()), None)
    if config_path is None:
        raise FileNotFoundError(
            "provider config not found. checked: "
            + ", ".join(str(p) for p in candidates)
        )
    with config_path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    return ProviderConfig(data=data, config_path=str(config_path))
