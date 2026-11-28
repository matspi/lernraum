"""Queries and rules shared by the API and the background jobs."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import date, timedelta

from lernraum import storage

# Days until a flashcard returns, by self rating. Fixed on purpose, see docs/design.md.
FLASHCARD_INTERVALS = {"again": 1, "unsure": 3, "known": 7}
CHOICE_QUIZ_LENGTH = 10
TEXT_QUIZ_LENGTH = 3


@dataclass(frozen=True)
class TopicStatus:
    status: str  # open (no material), new (not practiced), solid, unsure, weak
    correct: float
    answered: int


def topic_status(conn: sqlite3.Connection, topic_id: int, user: str) -> TopicStatus:
    material = conn.execute(
        "SELECT COUNT(*) FROM material_topics mt JOIN materials m ON m.id = mt.material_id"
        " WHERE mt.topic_id = ? AND m.status = 'ready'",
        (topic_id,),
    ).fetchone()[0]
    session = conn.execute(
        "SELECT s.id FROM quiz_sessions s"
        " WHERE s.topic_id = ? AND s.user = ? AND s.kind = 'choice'"
        " AND EXISTS (SELECT 1 FROM quiz_items i WHERE i.session_id = s.id AND i.result IS NOT NULL)"
        " ORDER BY s.id DESC LIMIT 1",
        (topic_id, user),
    ).fetchone()
    if session is None:
        return TopicStatus("new" if material else "open", 0, 0)
    rows = conn.execute(
        "SELECT result FROM quiz_items WHERE session_id = ? AND result IS NOT NULL",
        (session["id"],),
    ).fetchall()
    score = sum(1.0 if r["result"] == "correct" else 0.5 if r["result"] == "partial" else 0 for r in rows)
    ratio = score / len(rows)
    status = "solid" if ratio >= 0.8 else "unsure" if ratio >= 0.5 else "weak"
    return TopicStatus(status, score, len(rows))


def next_exam(conn: sqlite3.Connection, subject_id: int) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM exams WHERE subject_id = ? AND exam_date >= ? ORDER BY exam_date, id LIMIT 1",
        (subject_id, date.today().isoformat()),
    ).fetchone()


def exam_topic_ids(conn: sqlite3.Connection, exam_id: int) -> list[int]:
    rows = conn.execute("SELECT topic_id FROM exam_topics WHERE exam_id = ?", (exam_id,))
    return [row["topic_id"] for row in rows]


def record_practice(conn: sqlite3.Connection, user: str, subject_id: int) -> None:
    conn.execute(
        "INSERT OR IGNORE INTO practice_days (user, subject_id, day) VALUES (?, ?, ?)",
        (user, subject_id, date.today().isoformat()),
    )


def create_flashcard(
    conn: sqlite3.Connection,
    *,
    subject_id: int,
    topic_id: int | None,
    user: str,
    front: str,
    back: str,
    origin: str,
    origin_id: int | None,
) -> int | None:
    """Create a card due tomorrow. Returns None when the origin already has a card."""
    cursor = conn.execute(
        "INSERT OR IGNORE INTO flashcards"
        " (subject_id, topic_id, user, front, back, origin, origin_id, due_date)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            subject_id,
            topic_id,
            user,
            front,
            back,
            origin,
            origin_id,
            (date.today() + timedelta(days=1)).isoformat(),
        ),
    )
    return cursor.lastrowid if cursor.rowcount else None


def due_flashcards(conn: sqlite3.Connection, subject_id: int, user: str) -> list[sqlite3.Row]:
    """Cards due today, plus every card of the next exam's topics in the last two days before it."""
    today = date.today()
    cards = conn.execute(
        "SELECT * FROM flashcards WHERE subject_id = ? AND user = ? AND due_date <= ? ORDER BY due_date, id",
        (subject_id, user, today.isoformat()),
    ).fetchall()
    exam = next_exam(conn, subject_id)
    if exam is not None and date.fromisoformat(exam["exam_date"]) - today <= timedelta(days=2):
        topic_ids = exam_topic_ids(conn, exam["id"])
        query = (
            "SELECT * FROM flashcards WHERE subject_id = ? AND user = ? AND due_date > ?"
            " AND (last_reviewed_at IS NULL OR date(last_reviewed_at) < ?)"
        )
        params: list = [subject_id, user, today.isoformat(), today.isoformat()]
        if topic_ids:
            query += f" AND topic_id IN ({','.join('?' * len(topic_ids))})"
            params += topic_ids
        cards += conn.execute(query + " ORDER BY id", params).fetchall()
    return cards


def material_excerpts(
    conn: sqlite3.Connection,
    data_dir,
    subject_slug: str,
    topic_id: int | None,
    limit_per_file: int = 12_000,
    limit_total: int = 60_000,
) -> str:
    """Extracted text of the ready material of a topic (or of the whole subject)."""
    if topic_id is None:
        rows = conn.execute(
            "SELECT m.* FROM materials m JOIN subjects s ON s.id = m.subject_id"
            " WHERE s.slug = ? AND m.status = 'ready' ORDER BY m.id",
            (subject_slug,),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT m.* FROM materials m JOIN material_topics mt ON mt.material_id = m.id"
            " WHERE mt.topic_id = ? AND m.status = 'ready' ORDER BY m.id",
            (topic_id,),
        ).fetchall()
    parts: list[str] = []
    total = 0
    for row in rows:
        text = storage.read_text(storage.material_dir(data_dir, subject_slug, row["folder"]) / "text.md")
        if not text.strip():
            continue
        text = text[:limit_per_file]
        if total + len(text) > limit_total:
            break
        total += len(text)
        parts.append(f"### Datei: {row['title']}\n\n{text}")
    return "\n\n".join(parts)


def spec_excerpts(conn: sqlite3.Connection, data_dir, subject_slug: str, limit_total: int = 40_000) -> str:
    rows = conn.execute(
        "SELECT sp.* FROM specs sp JOIN subjects s ON s.id = sp.subject_id"
        " WHERE s.slug = ? AND sp.status = 'ready' ORDER BY sp.id",
        (subject_slug,),
    ).fetchall()
    parts, total = [], 0
    for row in rows:
        text = storage.read_text(storage.spec_dir(data_dir, subject_slug, row["folder"]) / "text.md")
        text = text[: max(0, limit_total - total)]
        if not text:
            break
        total += len(text)
        parts.append(f"### {row['title']}\n\n{text}")
    return "\n\n".join(parts)


def load_payload(row: sqlite3.Row) -> dict:
    return json.loads(row["payload"])
