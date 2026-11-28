"""Adapter for the Anthropic Messages API, authenticated with an API key."""

from __future__ import annotations

import base64

import httpx

from lernraum.llm.base import LlmError, LlmRequest

_IMAGE_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}


class AnthropicProvider:
    name = "anthropic"

    def __init__(
        self,
        api_key: str | None,
        model: str,
        base_url: str = "https://api.anthropic.com",
        timeout_seconds: int = 120,
        max_tokens: int = 8192,
    ):
        self.api_key = api_key
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.max_tokens = max_tokens

    def is_available(self) -> bool:
        return bool(self.api_key)

    def build_body(self, request: LlmRequest) -> dict:
        content: list[dict] = []
        for path in request.files:
            data = base64.standard_b64encode(path.read_bytes()).decode("ascii")
            suffix = path.suffix.lower()
            if suffix == ".pdf":
                source = {"type": "base64", "media_type": "application/pdf", "data": data}
                content.append({"type": "document", "source": source})
            elif suffix in _IMAGE_TYPES:
                source = {"type": "base64", "media_type": _IMAGE_TYPES[suffix], "data": data}
                content.append({"type": "image", "source": source})
            else:
                raise LlmError(f"Unsupported file type: {path.name}")
        content.append({"type": "text", "text": request.prompt})
        return {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "system": request.system,
            "messages": [{"role": "user", "content": content}],
        }

    def complete(self, request: LlmRequest) -> str:
        if not self.api_key:
            raise LlmError("LERNRAUM_ANTHROPIC_API_KEY is not set")
        try:
            response = httpx.post(
                f"{self.base_url}/v1/messages",
                headers={"x-api-key": self.api_key, "anthropic-version": "2023-06-01"},
                json=self.build_body(request),
                timeout=self.timeout_seconds,
            )
        except httpx.TimeoutException as error:
            raise LlmError(f"No answer within {self.timeout_seconds} seconds") from error
        except httpx.HTTPError as error:
            raise LlmError(f"Request failed: {error}") from error
        if response.status_code != 200:
            raise LlmError(f"API answered {response.status_code}: {response.text[:500]}")
        return self.parse_response(response.json())

    @staticmethod
    def parse_response(payload: dict) -> str:
        blocks = payload.get("content")
        if not isinstance(blocks, list):
            raise LlmError("API response has no content")
        text = "".join(block.get("text", "") for block in blocks if block.get("type") == "text")
        if not text.strip():
            raise LlmError("API response has no text")
        return text
