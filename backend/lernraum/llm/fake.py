from __future__ import annotations

from lernraum.llm.base import LlmRequest


class FakeProvider:
    """Deterministic stand-in for development and tests. Calls no model."""

    name = "fake"

    def is_available(self) -> bool:
        return True

    def complete(self, request: LlmRequest) -> str:
        return f"[fake:{request.task.value}] {request.prompt[:200]}"
