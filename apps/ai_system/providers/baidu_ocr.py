from __future__ import annotations

import base64
from datetime import datetime, timedelta, timezone

import httpx


class BaiduOcrClient:
    def __init__(self, api_key: str, secret_key: str, timeout: float = 30.0) -> None:
        self.api_key = api_key
        self.secret_key = secret_key
        self.timeout = timeout
        self._access_token: str | None = None
        self._expires_at: datetime | None = None

    def recognize_general_text(self, image_bytes: bytes) -> dict:
        token = self._get_access_token()
        encoded = base64.b64encode(image_bytes).decode("utf-8")
        # Try high-precision endpoints first, then standard endpoints.
        endpoints = ["accurate_basic", "accurate", "general_basic", "general"]
        last_error: RuntimeError | None = None
        with httpx.Client(timeout=self.timeout) as client:
            for endpoint in endpoints:
                url = f"https://aip.baidubce.com/rest/2.0/ocr/v1/{endpoint}"
                response = client.post(
                    url,
                    params={"access_token": token},
                    data={"image": encoded, "language_type": "CHN_ENG"},
                    headers={"Content-Type": "application/x-www-form-urlencoded"},
                )
                response.raise_for_status()
                data = response.json()
                if "error_code" not in data:
                    data["_ocr_endpoint"] = endpoint
                    return data
                error_code = data.get("error_code")
                error_msg = data.get("error_msg")
                if str(error_code) == "6":
                    last_error = RuntimeError(
                        f"baidu_ocr_error: 6 No permission on endpoint={endpoint} ({error_msg})"
                    )
                    continue
                raise RuntimeError(f"baidu_ocr_error: {error_code} {error_msg}")
        if last_error is not None:
            raise last_error
        raise RuntimeError("baidu_ocr_error: all endpoints failed")

    def _get_access_token(self) -> str:
        now = datetime.now(timezone.utc)
        if self._access_token and self._expires_at and now < self._expires_at:
            return self._access_token
        url = "https://aip.baidubce.com/oauth/2.0/token"
        with httpx.Client(timeout=self.timeout) as client:
            response = client.post(
                url,
                data={
                    "grant_type": "client_credentials",
                    "client_id": self.api_key,
                    "client_secret": self.secret_key,
                },
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
            response.raise_for_status()
            data = response.json()
        token = data.get("access_token")
        expires_in = data.get("expires_in", 0)
        if not token:
            raise RuntimeError(f"baidu_token_error: {data}")
        self._access_token = token
        self._expires_at = now + timedelta(seconds=max(int(expires_in) - 300, 60))
        return token
