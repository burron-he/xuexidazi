from __future__ import annotations

import base64
import json

import httpx


class QwenClient:
    def __init__(self, api_key: str, timeout: float = 60.0) -> None:
        self.api_key = api_key
        self.timeout = timeout
        self.base_url = "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions"

    def generate_json(
        self,
        prompt: str,
        model: str = "qwen-plus",
        max_tokens: int | None = None,
        temperature: float = 0.3,
    ) -> dict:
        text = self.chat(
            prompt=prompt,
            model=model,
            response_format={"type": "json_object"},
            max_tokens=max_tokens,
            temperature=temperature,
        )
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            cleaned = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
            return json.loads(cleaned)

    def chat(
        self,
        prompt: str,
        model: str = "qwen-plus",
        response_format: dict | None = None,
        max_tokens: int | None = None,
        temperature: float = 0.3,
    ) -> str:
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": temperature,
        }
        if response_format:
            payload["response_format"] = response_format
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens
        with httpx.Client(timeout=self.timeout) as client:
            response = client.post(
                self.base_url,
                headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                json=payload,
            )
            response.raise_for_status()
            data = response.json()
        return data["choices"][0]["message"]["content"]

    def vision_ocr(self, image_bytes: bytes, model: str = "qwen-vl-max-latest") -> str:
        image_b64 = base64.b64encode(image_bytes).decode("utf-8")
        payload = {
            "model": model,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "Please extract all visible text from this textbook image in reading order."},
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image_b64}"}},
                    ],
                }
            ],
            "temperature": 0.1,
        }
        with httpx.Client(timeout=self.timeout) as client:
            response = client.post(
                self.base_url,
                headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                json=payload,
            )
            response.raise_for_status()
            data = response.json()
        return data["choices"][0]["message"]["content"]

    def vision_classify_education(
        self,
        image_bytes: bytes,
        ocr_excerpt: str,
        model: str = "qwen-vl-max-latest",
    ) -> dict:
        image_b64 = base64.b64encode(image_bytes).decode("utf-8")
        prompt = (
            "你是K12图片分类器。请判断图片是否属于小学到高中教育场景（教材、试卷、练习、作业、课堂板书等）。"
            '严格输出JSON：{"decision":"pass|reject","is_education":true|false,"confidence":0-1,"subject_hint":"english|chinese|math|physics|chemistry|biology|history|geography|politics|unknown","reason":"","evidence":[]}'
            "。不要输出其他内容。"
            f"\n\nOCR文本（可能不完整）:\n{ocr_excerpt[:1500]}"
        )
        payload = {
            "model": model,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image_b64}"}},
                    ],
                }
            ],
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
        }
        with httpx.Client(timeout=self.timeout) as client:
            response = client.post(
                self.base_url,
                headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                json=payload,
            )
            response.raise_for_status()
            data = response.json()
        content = data["choices"][0]["message"]["content"]
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            cleaned = content.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
            return json.loads(cleaned)
