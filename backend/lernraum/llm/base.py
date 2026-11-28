from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from lernraum.config import Settings


class Task(StrEnum):
    """The four things the app asks a model to do."""

    INGEST_MATERIAL = "ingest_material"  # read photos and handwriting, needs vision
    EXPLAIN = "explain"  # topic texts and answers to questions about a passage
    GENERATE_QUESTIONS = "generate_questions"  # quiz, free text, flashcards, mock exams
    GIVE_FEEDBACK = "give_feedback"  # assess answers against criteria


@dataclass(frozen=True)
class LlmRequest:
    task: Task
    system: str
    prompt: str
    # Files the model has to look at (uploads). All files must share one directory.
    files: tuple[Path, ...] = ()


class LlmError(RuntimeError):
    pass


class LlmProvider(Protocol):
    name: str

    def is_available(self) -> bool: ...

    def complete(self, request: LlmRequest) -> str: ...


def build_provider(settings: Settings) -> LlmProvider:
    if settings.llm_provider == "fake":
        from lernraum.llm.fake import FakeProvider

        return FakeProvider()
    if settings.llm_provider == "claude_cli":
        from lernraum.llm.claude_cli import ClaudeCliProvider

        return ClaudeCliProvider(
            command=settings.claude_cli_command,
            model=settings.claude_cli_model,
            timeout_seconds=settings.llm_timeout_seconds,
        )
    raise LlmError(f"Unknown LERNRAUM_LLM_PROVIDER: {settings.llm_provider!r}")
