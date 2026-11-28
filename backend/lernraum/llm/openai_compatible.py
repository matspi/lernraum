"""Adapter for servers that speak the OpenAI chat completions protocol.

Covers self-hosted inference servers and hosted providers alike. Images are sent
as data URLs. PDFs are not part of that protocol, so their text layer is extracted
and sent as text. A scanned PDF without text layer cannot be read this way.
"""

from __future__ import annotations

import base64

import httpx

from lernraum.files import pdf_text
from lernraum.llm.base import LlmError, LlmRequest

_IMAGE_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}


class OpenAiCompatibleProvider:
    name = "openai_compatible"

    def __init__(
        self,
        base_url: str | None,
        api_key: str | None,
        model: str | None,
        timeout_seconds: int = 120,
    ):
        self.base_url = (base_url or "").rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout_seconds = timeout_seconds

    def is_available(self) -> bool:
        return bool(self.base_url and self.model)

    def build_body(self, request: LlmRequest) -> dict:
        parts: list[dict] = []
        extra_text = ""
        for path in request.files:
            suffix = path.suffix.lower()
            if suffix == ".pdf":
                text, _ = pdf_text(path)
                if not text.strip():
                    raise LlmError(
                        f"{path.name} has no text layer. This connection cannot read scanned PDFs."
                    )
                extra_text += f"\n\nInhalt von {path.name}:\n\n{text}"
            elif suffix in _IMAGE_TYPES:
                data = base64.standard_b64encode(path.read_bytes()).decode("ascii")
                url = f"data:{_IMAGE_TYPES[suffix]};base64,{data}"
                parts.append({"type": "image_url", "image_url": {"url": url}})
            else:
                raise LlmError(f"Unsupported file type: {path.name}")
        parts.insert(0, {"type": "text", "text": request.prompt + extra_text})
        user_content: str | list[dict] = parts if len(parts) > 1 else parts[0]["text"]
        return {
            "model": self.model,
            "messages": [
                {"role": "system", "content": request.system},
                {"role": "user", "content": user_content},
            ],
        }

    def complete(self, request: LlmRequest) -> str:
        if not self.is_available():
            raise LlmError("LERNRAUM_OPENAI_BASE_URL and LERNRAUM_OPENAI_MODEL must be set")
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        try:
            response = httpx.post(
                f"{self.base_url}/chat/completions",
                headers=headers,
                json=self.build_body(request),
                timeout=self.timeout_seconds,
            )
        except httpx.TimeoutException as error:
            raise LlmError(f"No answer within {self.timeout_seconds} seconds") from error
        except httpx.HTTPError as error:
            raise LlmError(f"Request failed: {error}") from error
        if response.status_code != 200:
            raise LlmError(f"Server answered {response.status_code}: {response.text[:500]}")
        return self.parse_response(response.json())

    @staticmethod
    def parse_response(payload: dict) -> str:
        try:
            text = payload["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as error:
            raise LlmError("Server response has no message") from error
        if not isinstance(text, str) or not text.strip():
            raise LlmError("Server response has no text")
        return text
