"""Background job handlers: everything that waits for a model."""

from __future__ import annotations

import json
import logging
import random
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

from lernraum import files, learning, storage
from lernraum.config import Settings
from lernraum.db import connect
from lernraum.jobs import enqueue, handler
from lernraum.llm.base import LlmError
from lernraum.llm.service import call, call_json

log = logging.getLogger(__name__)

# A PDF counts as having a usable text layer above this many characters per page.
_MIN_TEXT_PER_PAGE = 200
_KINDS = {"notes", "worksheet", "exam", "book", "other"}


def _db(settings: Settings) -> sqlite3.Connection:
    return connect(settings.db_path)


def _subject(conn: sqlite3.Connection, subject_id: int) -> sqlite3.Row:
    return conn.execute("SELECT * FROM subjects WHERE id = ?", (subject_id,)).fetchone()


def _topic_list(conn: sqlite3.Connection, subject_id: int) -> str:
    rows = conn.execute(
        "SELECT id, title FROM topics WHERE subject_id = ? ORDER BY id", (subject_id,)
    ).fetchall()
    if not rows:
        return "(noch keine)"
    return "\n".join(f"- {row['id']}: {row['title']}" for row in rows)


def upsert_topic(
    conn: sqlite3.Connection, subject_id: int, title: str, existing_id: Any = None
) -> int | None:
    title = " ".join(str(title).split())[:120]
    if isinstance(existing_id, int):
        row = conn.execute(
            "SELECT id FROM topics WHERE id = ? AND subject_id = ?", (existing_id, subject_id)
        ).fetchone()
        if row:
            return row["id"]
    if not title:
        return None
    slug = storage.slugify(title)[:80] or "thema"
    row = conn.execute(
        "SELECT id FROM topics WHERE subject_id = ? AND slug = ?", (subject_id, slug)
    ).fetchone()
    if row:
        return row["id"]
    cursor = conn.execute(
        "INSERT INTO topics (subject_id, slug, title) VALUES (?, ?, ?)", (subject_id, slug, title)
    )
    return int(cursor.lastrowid)


def _read_files(settings: Settings, folder: Path, originals: list[Path]) -> tuple[str, int]:
    """Text of uploads: the PDF text layer when it is usable, otherwise a model reads them."""
    if len(originals) == 1 and originals[0].suffix.lower() == ".pdf":
        text, pages = files.pdf_text(originals[0])
        if pages and len(text) >= _MIN_TEXT_PER_PAGE * pages:
            return text, pages
    prepared = files.prepare_for_model(originals, folder / "model")
    pages = sum(files.pdf_text(p)[1] if p.suffix == ".pdf" else 1 for p in originals)
    text = call(settings, "ingest_material", "Schreibe die Dateien ab.", tuple(prepared))
    return text.strip() + "\n", pages


# ---------- Material ----------


def _material_failed(settings: Settings, payload: dict, error: str) -> None:
    with closing(_db(settings)) as conn, conn:
        conn.execute(
            "UPDATE materials SET status = 'failed', error = ? WHERE id = ?",
            (error[:500], payload["material_id"]),
        )


@handler("ingest_material", on_failure=_material_failed)
def ingest_material(settings: Settings, payload: dict) -> None:
    with closing(_db(settings)) as conn:
        material = conn.execute("SELECT * FROM materials WHERE id = ?", (payload["material_id"],)).fetchone()
        if material is None:
            return
        subject = _subject(conn, material["subject_id"])
        folder = storage.material_dir(settings.data_dir, subject["slug"], material["folder"])
        text, pages = _read_files(settings, folder, storage.originals(folder))
        storage.write_text(folder / "text.md", text)
        with conn:
            conn.execute(
                "UPDATE materials SET status = 'ready', error = '', page_count = ? WHERE id = ?",
                (pages, material["id"]),
            )
        if not payload.get("skip_assign"):
            _assign(settings, conn, material, subject, text)


def _assign(
    settings: Settings, conn: sqlite3.Connection, material: sqlite3.Row, subject: sqlite3.Row, text: str
) -> None:
    prompt = (
        f"Fach: {subject['name']}\n\nVorhandene Themen:\n{_topic_list(conn, subject['id'])}\n\n"
        f"Eingelesener Text:\n\n{files.truncate(text, 15_000)}"
    )
    try:
        result = call_json(settings, "assign_material", prompt)
    except LlmError:
        return  # The material stays usable; topics can be assigned by hand.
    with conn:
        if material["title_is_auto"] and str(result.get("title", "")).strip():
            conn.execute(
                "UPDATE materials SET title = ? WHERE id = ?",
                (str(result["title"]).strip()[:120], material["id"]),
            )
        if material["kind"] == "other" and result.get("kind") in _KINDS:
            conn.execute("UPDATE materials SET kind = ? WHERE id = ?", (result["kind"], material["id"]))
        topic_ids = []
        for entry in (result.get("topics") or [])[:3]:
            if isinstance(entry, dict):
                topic_id = upsert_topic(conn, subject["id"], entry.get("title", ""), entry.get("existing_id"))
                if topic_id:
                    topic_ids.append(topic_id)
        for topic_id in topic_ids:
            conn.execute(
                "INSERT OR IGNORE INTO material_topics (material_id, topic_id) VALUES (?, ?)",
                (material["id"], topic_id),
            )
        refresh_topic_texts(conn, topic_ids)


def refresh_topic_texts(conn: sqlite3.Connection, topic_ids: list[int]) -> None:
    """Rewrite topic texts that exist already, because their material has changed."""
    for topic_id in topic_ids:
        row = conn.execute("SELECT text_status FROM topics WHERE id = ?", (topic_id,)).fetchone()
        if row and row["text_status"] in ("ready", "failed"):
            conn.execute("UPDATE topics SET text_status = 'queued' WHERE id = ?", (topic_id,))
            enqueue(conn, "topic_text", topic_id=topic_id)


# ---------- Specs ----------


def _spec_failed(settings: Settings, payload: dict, error: str) -> None:
    with closing(_db(settings)) as conn, conn:
        conn.execute(
            "UPDATE specs SET status = 'failed', error = ? WHERE id = ?",
            (error[:500], payload["spec_id"]),
        )


@handler("ingest_spec", on_failure=_spec_failed)
def ingest_spec(settings: Settings, payload: dict) -> None:
    with closing(_db(settings)) as conn:
        spec = conn.execute("SELECT * FROM specs WHERE id = ?", (payload["spec_id"],)).fetchone()
        if spec is None:
            return
        subject = _subject(conn, spec["subject_id"])
        folder = storage.spec_dir(settings.data_dir, subject["slug"], spec["folder"])
        text, pages = _read_files(settings, folder, storage.originals(folder))
        storage.write_text(folder / "text.md", text)
        with conn:
            conn.execute(
                "UPDATE specs SET status = 'ready', error = '', page_count = ? WHERE id = ?",
                (pages, spec["id"]),
            )
            enqueue(conn, "derive_spec_topics", subject_id=subject["id"])


@handler("derive_spec_topics")
def derive_spec_topics(settings: Settings, payload: dict) -> None:
    with closing(_db(settings)) as conn:
        subject = _subject(conn, payload["subject_id"])
        specs = learning.spec_excerpts(conn, settings.data_dir, subject["slug"], 80_000)
        if not specs.strip():
            return
        course = "Leistungsfach" if subject["course_type"] == "advanced" else "Basisfach"
        prompt = (
            f"Fach: {subject['name']}\nKursart: {course}\nKlassenstufe: {subject['grade_level']}\n\n"
            f"Vorhandene Themen:\n{_topic_list(conn, subject['id'])}\n\nVorgaben:\n\n{specs}"
        )
        result = call_json(settings, "derive_spec_topics", prompt)
        with conn:
            for entry in (result.get("topics") or [])[:25]:
                if not isinstance(entry, dict):
                    continue
                topic_id = upsert_topic(conn, subject["id"], entry.get("title", ""), entry.get("existing_id"))
                if topic_id:
                    conn.execute(
                        "UPDATE topics SET in_specs = 1, spec_reference = ? WHERE id = ?",
                        (str(entry.get("reference", ""))[:120], topic_id),
                    )


# ---------- Topic texts ----------


def _topic_failed(settings: Settings, payload: dict, error: str) -> None:
    with closing(_db(settings)) as conn, conn:
        conn.execute(
            "UPDATE topics SET text_status = 'failed', text_error = ? WHERE id = ?",
            (error[:500], payload["topic_id"]),
        )


@handler("topic_text", on_failure=_topic_failed)
def topic_text(settings: Settings, payload: dict) -> None:
    with closing(_db(settings)) as conn:
        topic = conn.execute("SELECT * FROM topics WHERE id = ?", (payload["topic_id"],)).fetchone()
        if topic is None:
            return
        subject = _subject(conn, topic["subject_id"])
        material = learning.material_excerpts(conn, settings.data_dir, subject["slug"], topic["id"])
        specs = learning.spec_excerpts(conn, settings.data_dir, subject["slug"], 20_000)
        prompt = (
            f"Fach: {subject['name']}\nThema: {topic['title']}\n"
            f"Bezug in den Vorgaben: {topic['spec_reference'] or 'unbekannt'}\n\n"
            f"Material:\n\n{material or '(kein Material zu diesem Thema)'}\n\n"
            f"Vorgaben:\n\n{specs or '(keine Vorgaben hinterlegt)'}"
        )
        text = call(settings, "topic_text", prompt)
        storage.write_text(
            storage.topic_path(settings.data_dir, subject["slug"], topic["slug"]), text.strip() + "\n"
        )
        with conn:
            conn.execute(
                "UPDATE topics SET text_status = 'ready', text_error = '' WHERE id = ?",
                (topic["id"],),
            )


# ---------- Quizzes ----------


def _quiz_failed(settings: Settings, payload: dict, error: str) -> None:
    with closing(_db(settings)) as conn, conn:
        conn.execute(
            "UPDATE quiz_sessions SET status = 'failed', error = ? WHERE id = ?",
            (error[:500], payload["session_id"]),
        )


def _question_prompt(conn, settings, topic, subject, count, kind, similar_to=None) -> str:
    previous = conn.execute(
        "SELECT prompt FROM questions WHERE topic_id = ? AND kind = ? ORDER BY id DESC LIMIT 40",
        (topic["id"], kind),
    ).fetchall()
    material = learning.material_excerpts(
        conn, settings.data_dir, subject["slug"], topic["id"], limit_total=40_000
    )
    topic_text_md = storage.read_text(storage.topic_path(settings.data_dir, subject["slug"], topic["slug"]))
    previous_text = "\n".join(f"- {row['prompt']}" for row in previous) or "(keine)"
    model_question = (
        f"Vorbild, gleicher Typ und gleiche Schwierigkeit:\n{similar_to}\n\n" if similar_to else ""
    )
    return (
        f"Fach: {subject['name']}\nThema: {topic['title']}\nAnzahl: {count}\n\n{model_question}"
        f"Bisherige Fragen:\n{previous_text}\n\n"
        f"Thementext:\n\n{topic_text_md or '(noch keiner)'}\n\n"
        f"Material:\n\n{material or '(kein Material zu diesem Thema)'}"
    )


def generate_questions(
    settings: Settings,
    conn: sqlite3.Connection,
    topic: sqlite3.Row,
    kind: str,
    count: int,
    similar_to: str | None = None,
) -> list[int]:
    subject = _subject(conn, topic["subject_id"])
    prompt = _question_prompt(conn, settings, topic, subject, count, kind, similar_to)
    if kind == "choice":
        result = call_json(settings, "choice_questions", prompt)
        entries = [q for q in (result.get("questions") or []) if _valid_choice(q)]
        usable = [q for q in entries if not _gives_answer_away(q["options"])]
        if len(usable) < len(entries):
            log.info("Dropped %d questions whose form gave the answer away", len(entries) - len(usable))
        entries = usable
    else:
        result = call_json(settings, "text_tasks", prompt)
        entries = [t for t in (result.get("tasks") or []) if isinstance(t, dict) and t.get("prompt")]
    if not entries:
        raise LlmError("The model returned no usable questions")
    ids = []
    with conn:
        for entry in entries[:count]:
            if kind == "choice":
                options = [
                    {
                        "text": str(o["text"]),
                        "correct": bool(o.get("correct")),
                        "misconception": str(o.get("misconception") or ""),
                    }
                    for o in entry["options"]
                ]
                # Models tend to put the right answer first or second; the position is drawn here.
                random.shuffle(options)
                payload = {
                    "options": options,
                    "explanation": str(entry.get("explanation") or ""),
                    "source": str(entry.get("source") or ""),
                }
            else:
                payload = {
                    "instruction": str(entry.get("instruction") or ""),
                    "word_target": int(entry.get("word_target") or 60),
                    "criteria": [str(c) for c in (entry.get("criteria") or [])][:6],
                }
            cursor = conn.execute(
                "INSERT INTO questions (topic_id, kind, prompt, payload) VALUES (?, ?, ?, ?)",
                (topic["id"], kind, str(entry["prompt"]), json.dumps(payload)),
            )
            ids.append(int(cursor.lastrowid))
    return ids


def _valid_choice(question: Any) -> bool:
    if not isinstance(question, dict) or not question.get("prompt"):
        return False
    options = question.get("options")
    if not isinstance(options, list) or not 2 <= len(options) <= 6:
        return False
    if not all(isinstance(o, dict) and o.get("text") for o in options):
        return False
    return sum(1 for o in options if o.get("correct")) == 1


def _gives_answer_away(options: list[dict]) -> bool:
    """True when the right answer stands out by its form alone.

    The prompt asks for options of equal length and notation; this catches the cases
    where the model ignored that: the right answer is much longer than every wrong
    one, or it is the only one with a formula.
    """
    right = next(str(o["text"]) for o in options if o.get("correct"))
    wrong = [str(o["text"]) for o in options if not o.get("correct")]
    longest_wrong = max(len(text) for text in wrong)
    if len(right) > 1.8 * longest_wrong and len(right) - longest_wrong > 15:
        return True
    return "$" in right and not any("$" in text for text in wrong)


@handler("prepare_quiz", on_failure=_quiz_failed)
def prepare_quiz(settings: Settings, payload: dict) -> None:
    with closing(_db(settings)) as conn:
        session = conn.execute(
            "SELECT * FROM quiz_sessions WHERE id = ?", (payload["session_id"],)
        ).fetchone()
        if session is None:
            return
        topic = conn.execute("SELECT * FROM topics WHERE id = ?", (session["topic_id"],)).fetchone()
        length = learning.CHOICE_QUIZ_LENGTH if session["kind"] == "choice" else learning.TEXT_QUIZ_LENGTH
        # Questions this user has not seen yet are used first.
        unused = [
            row["id"]
            for row in conn.execute(
                "SELECT q.id FROM questions q WHERE q.topic_id = ? AND q.kind = ?"
                " AND NOT EXISTS (SELECT 1 FROM quiz_items i JOIN quiz_sessions s ON s.id = i.session_id"
                "   WHERE i.question_id = q.id AND s.user = ?)"
                " ORDER BY q.id LIMIT ?",
                (topic["id"], session["kind"], session["user"], length),
            )
        ]
        if len(unused) < length:
            unused += generate_questions(settings, conn, topic, session["kind"], length - len(unused))
        with conn:
            for position, question_id in enumerate(unused[:length], start=1):
                conn.execute(
                    "INSERT INTO quiz_items (session_id, question_id, position) VALUES (?, ?, ?)",
                    (session["id"], question_id, position),
                )
            conn.execute("UPDATE quiz_sessions SET status = 'active' WHERE id = ?", (session["id"],))


# ---------- Mock exams ----------


def _mock_failed(settings: Settings, payload: dict, error: str) -> None:
    with closing(_db(settings)) as conn, conn:
        status = "submitted" if payload.get("correction") else "failed"
        conn.execute(
            "UPDATE mock_exams SET status = ?, error = ? WHERE id = ?",
            (status, error[:500], payload["mock_exam_id"]),
        )


@handler("mock_exam", on_failure=_mock_failed)
def mock_exam(settings: Settings, payload: dict) -> None:
    with closing(_db(settings)) as conn:
        exam = conn.execute("SELECT * FROM mock_exams WHERE id = ?", (payload["mock_exam_id"],)).fetchone()
        subject = _subject(conn, exam["subject_id"])
        topic_ids = payload.get("topic_ids") or []
        if topic_ids:
            topics = conn.execute(
                f"SELECT * FROM topics WHERE id IN ({','.join('?' * len(topic_ids))})", topic_ids
            ).fetchall()
        else:
            topics = conn.execute("SELECT * FROM topics WHERE subject_id = ?", (subject["id"],)).fetchall()
        material = "\n\n".join(
            learning.material_excerpts(
                conn, settings.data_dir, subject["slug"], t["id"], limit_per_file=6_000, limit_total=15_000
            )
            for t in topics
        )
        templates = conn.execute(
            "SELECT * FROM materials WHERE subject_id = ? AND kind = 'exam' AND status = 'ready'"
            " ORDER BY id DESC LIMIT 2",
            (subject["id"],),
        ).fetchall()
        template_text = "\n\n".join(
            storage.read_text(
                storage.material_dir(settings.data_dir, subject["slug"], row["folder"]) / "text.md"
            )[:10_000]
            for row in templates
        )
        topic_titles = "\n".join(f"- {t['title']}" for t in topics) or "(alle)"
        prompt = (
            f"Fach: {subject['name']}\nZeit: {exam['duration_minutes']} Minuten\n\n"
            f"Themen:\n{topic_titles}\n\n"
            f"Echte Klausuren als Vorlage:\n\n{template_text or '(keine)'}\n\n"
            f"Material:\n\n{material[:60_000] or '(kein Material)'}"
        )
        result = call_json(settings, "mock_exam", prompt)
        tasks_md = str(result.get("tasks_markdown") or "").strip()
        solution_md = str(result.get("solution_markdown") or "").strip()
        if not tasks_md:
            raise LlmError("The model returned no tasks")
        folder = storage.mock_exam_dir(settings.data_dir, subject["slug"], exam["number"])
        storage.write_text(folder / "tasks.md", tasks_md + "\n")
        storage.write_text(folder / "solution.md", solution_md + "\n")
        with conn:
            conn.execute("UPDATE mock_exams SET status = 'ready', error = '' WHERE id = ?", (exam["id"],))


@handler("correct_mock_exam", on_failure=_mock_failed)
def correct_mock_exam(settings: Settings, payload: dict) -> None:
    with closing(_db(settings)) as conn:
        exam = conn.execute("SELECT * FROM mock_exams WHERE id = ?", (payload["mock_exam_id"],)).fetchone()
        subject = _subject(conn, exam["subject_id"])
        folder = storage.mock_exam_dir(settings.data_dir, subject["slug"], exam["number"])
        submission = folder / "submission"
        text, _ = _read_files(settings, submission, storage.originals(submission))
        storage.write_text(submission / "text.md", text)
        prompt = (
            f"Fach: {subject['name']}\n\nAufgaben:\n\n{storage.read_text(folder / 'tasks.md')}\n\n"
            f"Musterlösung:\n\n{storage.read_text(folder / 'solution.md')}\n\n"
            f"Lösung der Schülerin (abgeschrieben):\n\n{text}"
        )
        correction = call(settings, "mock_exam_correction", prompt)
        storage.write_text(folder / "correction.md", correction.strip() + "\n")
        with conn:
            conn.execute("UPDATE mock_exams SET status = 'corrected', error = '' WHERE id = ?", (exam["id"],))
