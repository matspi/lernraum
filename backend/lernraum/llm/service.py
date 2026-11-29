"""The only way the app talks to a model.

Resolves the provider for a task (settings screen first, environment second),
assembles the system prompt, calls the provider and records the call for the
statistics on the settings screen.
"""

from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Any

from lernraum import app_settings
from lernraum.config import Settings
from lernraum.db import connect
from lernraum.llm.base import LlmError, LlmProvider, LlmRequest, Task, build_provider
from lernraum.prompting import build_system_prompt

OPERATION_TASKS: dict[str, Task] = {
    "ingest_material": Task.INGEST_MATERIAL,
    "assign_material": Task.INGEST_MATERIAL,
    "derive_spec_topics": Task.INGEST_MATERIAL,
    "topic_text": Task.EXPLAIN,
    "answer_note": Task.EXPLAIN,
    "ask_subject": Task.EXPLAIN,
    "explain_answer": Task.EXPLAIN,
    "flashcard_draft": Task.EXPLAIN,
    "choice_questions": Task.GENERATE_QUESTIONS,
    "text_tasks": Task.GENERATE_QUESTIONS,
    "mock_exam": Task.GENERATE_QUESTIONS,
    "text_feedback": Task.GIVE_FEEDBACK,
    "mock_exam_correction": Task.GIVE_FEEDBACK,
    "connection_test": Task.EXPLAIN,
}


def provider_name_for(settings: Settings, task: Task) -> str:
    chosen = app_settings.load(settings.data_dir)
    return chosen.task_providers.get(task.value) or chosen.default_provider or settings.llm_provider


def provider_for(settings: Settings, task: Task) -> LlmProvider:
    return build_provider(settings, provider_name_for(settings, task))


def _record(
    settings: Settings, task: Task, operation: str, provider: str, ok: bool, duration_ms: int, error: str
) -> None:
    conn = connect(settings.db_path)
    try:
        with conn:
            conn.execute(
                "INSERT INTO llm_calls (task, operation, provider, ok, duration_ms, error)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (task.value, operation, provider, int(ok), duration_ms, error[:500]),
            )
    finally:
        conn.close()


def call(
    settings: Settings,
    operation: str,
    prompt: str,
    files: tuple[Path, ...] = (),
    provider_name: str | None = None,
) -> str:
    task = OPERATION_TASKS[operation]
    name = provider_name or provider_name_for(settings, task)
    request = LlmRequest(
        task=task,
        system=build_system_prompt(settings.data_dir, task, operation),
        prompt=prompt,
        files=files,
        operation=operation,
    )
    started = time.monotonic()
    try:
        provider = build_provider(settings, name)
        text = provider.complete(request)
    except LlmError as error:
        _record(settings, task, operation, name, False, _ms(started), str(error))
        raise
    except Exception as error:  # noqa: BLE001 - any adapter failure is a failed call
        _record(settings, task, operation, name, False, _ms(started), repr(error))
        raise LlmError(f"Unexpected error in {name}: {error!r}") from error
    _record(settings, task, operation, name, True, _ms(started), "")
    return text


def call_json(
    settings: Settings, operation: str, prompt: str, files: tuple[Path, ...] = ()
) -> dict[str, Any]:
    return extract_json(call(settings, operation, prompt, files))


def _ms(started: float) -> int:
    return int((time.monotonic() - started) * 1000)


_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL)


def extract_json(text: str) -> dict[str, Any]:
    """Parse the JSON object in a model answer, tolerating code fences and stray prose."""
    candidates = [match.group(1) for match in _FENCE.finditer(text)] + [text]
    for candidate in candidates:
        start, end = candidate.find("{"), candidate.rfind("}")
        if start == -1 or end <= start:
            continue
        try:
            value = json.loads(candidate[start : end + 1])
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            return value
    raise LlmError("The model did not answer with valid JSON")
