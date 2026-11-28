"""Content layout on disk.

<data_dir>/
  lernraum.db
  backups/
  prompts/base.md   edited base prompt, absent while the shipped default is in use
  subjects/<slug>/
    specs/        curriculum and exam regulations (the yardstick)
    material/     one folder per upload: original/ and text.md
    topics/       generated topic texts as Markdown
    mock-exams/   generated mock exams and uploaded submissions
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


def count_material(data_dir: Path, slug: str) -> int:
    """Number of uploads of a subject. Each upload is one folder below material/."""
    material = subject_dir(data_dir, slug) / "material"
    if not material.is_dir():
        return 0
    return sum(1 for entry in material.iterdir() if entry.is_dir())
