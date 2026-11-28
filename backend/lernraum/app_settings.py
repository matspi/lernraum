"""Settings that are changed in the interface. Stored as <data_dir>/settings.json.

Secrets and endpoints stay in the environment. This file only says which of the
configured connections is used, in general and per task.
"""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, Field, ValidationError


class AppSettings(BaseModel):
    # None: use LERNRAUM_LLM_PROVIDER.
    default_provider: str | None = None
    # Task value -> provider name. Missing tasks use the default.
    task_providers: dict[str, str] = Field(default_factory=dict)


def _path(data_dir: Path) -> Path:
    return data_dir / "settings.json"


def load(data_dir: Path) -> AppSettings:
    path = _path(data_dir)
    if not path.is_file():
        return AppSettings()
    try:
        return AppSettings.model_validate(json.loads(path.read_text(encoding="utf-8")))
    except (json.JSONDecodeError, ValidationError):
        return AppSettings()


def save(data_dir: Path, settings: AppSettings) -> None:
    path = _path(data_dir)
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(settings.model_dump_json(indent=2), encoding="utf-8")
    temporary.replace(path)
