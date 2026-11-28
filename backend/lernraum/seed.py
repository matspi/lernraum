"""Demo data for local development (LERNRAUM_SEED_DEMO=true). Only fills an empty database."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from lernraum import storage
from lernraum.db import connect

# (name, color, course_type, days until the next exam or None)
_DEMO_SUBJECTS = [
    ("Mathematik", "yellow", "basic", 12),
    ("Deutsch", "pink", "advanced", 19),
    ("Englisch", "blue", "advanced", 5),
    ("Biologie", "green", "basic", None),
    ("Geschichte", "orange", "basic", None),
]


def seed_demo(db_path: Path, data_dir: Path) -> bool:
    conn = connect(db_path)
    try:
        if conn.execute("SELECT 1 FROM subjects LIMIT 1").fetchone():
            return False
        with conn:
            for name, color, course_type, days in _DEMO_SUBJECTS:
                slug = storage.slugify(name)
                cursor = conn.execute(
                    "INSERT INTO subjects (slug, name, color, course_type, grade_level)"
                    " VALUES (?, ?, ?, ?, ?)",
                    (slug, name, color, course_type, "Klasse 11 · Kursstufe J1"),
                )
                storage.ensure_subject_dirs(data_dir, slug)
                if days is not None:
                    conn.execute(
                        "INSERT INTO exams (subject_id, title, exam_date) VALUES (?, ?, ?)",
                        (
                            cursor.lastrowid,
                            "Klausur Nr. 2",
                            (date.today() + timedelta(days=days)).isoformat(),
                        ),
                    )
        return True
    finally:
        conn.close()
