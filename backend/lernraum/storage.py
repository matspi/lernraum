"""Content layout on disk.

<data_dir>/
  lernraum.db
  settings.json        connection choice from the settings screen
  backups/
  prompts/base.md      edited base prompt, absent while the shipped default is in use
  subjects/<slug>/
    specs/<id>/        original.pdf and text.md: curriculum and exam regulations
    material/<id>/     original/ (uploads), model/ (prepared for the model), text.md
    topics/<slug>.md   generated topic texts
    mock-exams/<n>/    tasks.md, solution.md, submission/, correction.md
"""

from __future__ import annotations

import re
from pathlib import Path

SUBJECT_FOLDERS = ("specs", "material", "topics", "mock-exams")

_TRANSLITERATION = str.maketrans(
    {"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss", "Ä": "ae", "Ö": "oe", "Ü": "ue"}
)


def slugify(name: str) -> str:
    text = name.translate(_TRANSLITERATION).lower()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def subject_dir(data_dir: Path, slug: str) -> Path:
    return data_dir / "subjects" / slug


def ensure_subject_dirs(data_dir: Path, slug: str) -> Path:
    root = subject_dir(data_dir, slug)
    for folder in SUBJECT_FOLDERS:
        (root / folder).mkdir(parents=True, exist_ok=True)
    return root


def material_dir(data_dir: Path, subject_slug: str, folder: str) -> Path:
    return subject_dir(data_dir, subject_slug) / "material" / folder


def spec_dir(data_dir: Path, subject_slug: str, folder: str) -> Path:
    return subject_dir(data_dir, subject_slug) / "specs" / folder


def topic_path(data_dir: Path, subject_slug: str, topic_slug: str) -> Path:
    return subject_dir(data_dir, subject_slug) / "topics" / f"{topic_slug}.md"


def mock_exam_dir(data_dir: Path, subject_slug: str, number: int) -> Path:
    return subject_dir(data_dir, subject_slug) / "mock-exams" / str(number)


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(content, encoding="utf-8")
    temporary.replace(path)


def originals(folder: Path) -> list[Path]:
    original = folder / "original"
    if not original.is_dir():
        return []
    return sorted(path for path in original.iterdir() if path.is_file())
