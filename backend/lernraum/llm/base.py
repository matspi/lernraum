from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from lernraum.config import Settings


class Task(StrEnum):
    """The four things the app asks a model to do. A provider can be chosen per task."""

    INGEST_MATERIAL = "ingest_material"  # read photos and handwriting, needs vision
    EXPLAIN = "explain"  # topic texts and answers to questions
    GENERATE_QUESTIONS = "generate_questions"  # quiz, free text, mock exams
    GIVE_FEEDBACK = "give_feedback"  # assess answers against criteria


PROVIDER_NAMES = ("fake", "claude_cli", "anthropic", "openai_compatible")


@dataclass(frozen=True)
class LlmRequest:
    task: Task
    system: str
    prompt: str
    # Files the model has to look at (uploads). All files must share one directory.
    files: tuple[Path, ...] = ()
    # The concrete operation within the task, see prompt_templates/operations.
    operation: str = ""


class LlmError(RuntimeError):
    pass


class LlmProvider(Protocol):
    name: str

    def is_available(self) -> bool: ...

    def complete(self, request: LlmRequest) -> str: ...


def build_provider(settings: Settings, name: str | None = None) -> LlmProvider:
    name = name or settings.llm_provider
    if name == "fake":
        from lernraum.llm.fake import FakeProvider

        return FakeProvider()
    if name == "claude_cli":
        from lernraum.llm.claude_cli import ClaudeCliProvider

        return ClaudeCliProvider(
            command=settings.claude_cli_command,
            model=settings.claude_cli_model,
            timeout_seconds=settings.llm_timeout_seconds,
        )
    if name == "anthropic":
        from lernraum.llm.anthropic_api import AnthropicProvider

        return AnthropicProvider(
            api_key=settings.anthropic_api_key,
            model=settings.anthropic_model,
            base_url=settings.anthropic_base_url,
            timeout_seconds=settings.llm_timeout_seconds,
        )
    if name == "openai_compatible":
        from lernraum.llm.openai_compatible import OpenAiCompatibleProvider

        return OpenAiCompatibleProvider(
            base_url=settings.openai_base_url,
            api_key=settings.openai_api_key,
            model=settings.openai_model,
            timeout_seconds=settings.llm_timeout_seconds,
        )
    raise LlmError(f"Unknown model provider: {name!r}")
