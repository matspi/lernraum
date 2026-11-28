"""Administration: model connection and base prompt."""

from __future__ import annotations

import sqlite3
import time
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from lernraum import app_settings, prompting
from lernraum.api.common import settings_of
from lernraum.auth import User, require_admin
from lernraum.config import Settings
from lernraum.db import get_db
from lernraum.llm.base import PROVIDER_NAMES, LlmError, Task, build_provider
from lernraum.llm.service import call, provider_name_for

router = APIRouter(prefix="/settings", dependencies=[Depends(require_admin)])


class BasePrompt(BaseModel):
    content: str
    is_default: bool


class BasePromptUpdate(BaseModel):
    content: str = Field(max_length=prompting.MAX_BASE_PROMPT_CHARS)


class ProviderInfo(BaseModel):
    name: str
    available: bool
    detail: str


class TaskUsage(BaseModel):
    task: str
    provider: str
    calls: int
    failures: int


class Failure(BaseModel):
    created_at: str
    operation: str
    provider: str
    error: str


class LlmSettings(BaseModel):
    env_default: str
    default_provider: str
    task_providers: dict[str, str | None]
    effective: dict[str, str]
    providers: list[ProviderInfo]
    calls_this_week: int
    average_ms: int
    usage: list[TaskUsage]
    failures: list[Failure]


class LlmSettingsUpdate(BaseModel):
    default_provider: str | None = None
    task_providers: dict[str, str | None] = {}


class TestRequest(BaseModel):
    provider: str


class TestResult(BaseModel):
    ok: bool
    duration_ms: int
    answer: str
    error: str


def _detail(settings: Settings, name: str) -> str:
    if name == "fake":
        return "Antwortet mit Platzhaltern, ruft kein Modell auf"
    if name == "claude_cli":
        return (
            f"Befehl {settings.claude_cli_command}, Modell {settings.claude_cli_model or 'Standard des CLI'}"
        )
    if name == "anthropic":
        key = "Schlüssel gesetzt" if settings.anthropic_api_key else "kein Schlüssel"
        return f"Modell {settings.anthropic_model}, {key}"
    if name == "openai_compatible":
        if not settings.openai_base_url:
            return "keine Adresse gesetzt"
        return f"{settings.openai_base_url}, Modell {settings.openai_model or 'nicht gesetzt'}"
    return ""


def _llm_settings(settings: Settings, conn: sqlite3.Connection) -> LlmSettings:
    chosen = app_settings.load(settings.data_dir)
    since = (date.today() - timedelta(days=date.today().weekday())).isoformat()
    totals = conn.execute(
        "SELECT COUNT(*), COALESCE(AVG(duration_ms), 0) FROM llm_calls WHERE date(created_at) >= ?",
        (since,),
    ).fetchone()
    usage = conn.execute(
        "SELECT task, provider, COUNT(*) AS calls, SUM(1 - ok) AS failures FROM llm_calls"
        " WHERE date(created_at) >= ? GROUP BY task, provider ORDER BY calls DESC",
        (since,),
    ).fetchall()
    failures = conn.execute(
        "SELECT created_at, operation, provider, error FROM llm_calls WHERE ok = 0 ORDER BY id DESC LIMIT 5"
    ).fetchall()
    return LlmSettings(
        env_default=settings.llm_provider,
        default_provider=chosen.default_provider or settings.llm_provider,
        task_providers={task.value: chosen.task_providers.get(task.value) for task in Task},
        effective={task.value: provider_name_for(settings, task) for task in Task},
        providers=[
            ProviderInfo(
                name=name,
                available=build_provider(settings, name).is_available(),
                detail=_detail(settings, name),
            )
            for name in PROVIDER_NAMES
        ],
        calls_this_week=totals[0],
        average_ms=int(totals[1]),
        usage=[
            TaskUsage(task=u["task"], provider=u["provider"], calls=u["calls"], failures=u["failures"])
            for u in usage
        ],
        failures=[Failure(**dict(f)) for f in failures],
    )


@router.get("/llm", response_model=LlmSettings)
def get_llm_settings(request: Request, conn: sqlite3.Connection = Depends(get_db)) -> LlmSettings:
    return _llm_settings(settings_of(request), conn)


@router.put("/llm", response_model=LlmSettings)
def update_llm_settings(
    body: LlmSettingsUpdate, request: Request, conn: sqlite3.Connection = Depends(get_db)
) -> LlmSettings:
    settings = settings_of(request)
    names = set(PROVIDER_NAMES)
    if body.default_provider is not None and body.default_provider not in names:
        raise HTTPException(status_code=422, detail="Unknown provider")
    tasks = {task.value for task in Task}
    mapping: dict[str, str] = {}
    for task, name in body.task_providers.items():
        if task not in tasks or (name is not None and name not in names):
            raise HTTPException(status_code=422, detail="Unknown task or provider")
        if name:
            mapping[task] = name
    app_settings.save(
        settings.data_dir,
        app_settings.AppSettings(default_provider=body.default_provider, task_providers=mapping),
    )
    return _llm_settings(settings, conn)


@router.post("/llm/test", response_model=TestResult)
def test_connection(body: TestRequest, request: Request) -> TestResult:
    if body.provider not in PROVIDER_NAMES:
        raise HTTPException(status_code=422, detail="Unknown provider")
    started = time.monotonic()
    try:
        answer = call(settings_of(request), "connection_test", "Test", provider_name=body.provider)
    except LlmError as error:
        return TestResult(
            ok=False, duration_ms=int((time.monotonic() - started) * 1000), answer="", error=str(error)
        )
    return TestResult(
        ok=True, duration_ms=int((time.monotonic() - started) * 1000), answer=answer.strip()[:200], error=""
    )


def _read(request: Request) -> BasePrompt:
    content, is_default = prompting.read_base_prompt(settings_of(request).data_dir)
    return BasePrompt(content=content, is_default=is_default)


@router.get("/base-prompt", response_model=BasePrompt)
def get_base_prompt(request: Request) -> BasePrompt:
    return _read(request)


@router.put("/base-prompt", response_model=BasePrompt)
def update_base_prompt(update: BasePromptUpdate, request: Request) -> BasePrompt:
    if not update.content.strip():
        raise HTTPException(status_code=422, detail="The base prompt must not be empty")
    prompting.write_base_prompt(settings_of(request).data_dir, update.content)
    return _read(request)


@router.delete("/base-prompt", response_model=BasePrompt)
def reset_base_prompt(request: Request) -> BasePrompt:
    """Discard the edited prompt and return to the shipped default."""
    prompting.reset_base_prompt(settings_of(request).data_dir)
    return _read(request)


__all__ = ["router", "User"]
