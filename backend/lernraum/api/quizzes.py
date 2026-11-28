"""Quizzes: multiple choice and free text, with feedback."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, StringConstraints

from lernraum import learning
from lernraum.api.common import row_or_404, settings_of, subject_by_id, subject_by_slug, wake_worker
from lernraum.auth import User, current_user
from lernraum.db import get_db
from lernraum.jobs import enqueue
from lernraum.llm.service import call, call_json
from lernraum.processing import generate_questions

router = APIRouter(dependencies=[Depends(current_user)])

Kind = Literal["choice", "text"]
Result = Literal["correct", "partial", "wrong"]


class Criterion(BaseModel):
    name: str
    status: Literal["solid", "unsure", "missing"]


class Annotation(BaseModel):
    quote: str
    comment: str


class ItemOut(BaseModel):
    position: int
    prompt: str
    kind: Kind
    answered: bool
    result: Result | None
    # Multiple choice
    options: list[str] = []
    chosen: int | None = None
    correct_index: int | None = None
    misconception: str = ""
    explanation: str = ""
    source: str = ""
    # Free text
    instruction: str = ""
    word_target: int = 0
    answer_text: str = ""
    revision: int = 0
    criteria_feedback: list[Criterion] = []
    annotations: list[Annotation] = []


class SessionOut(BaseModel):
    id: int
    topic_id: int
    topic_title: str
    subject_slug: str
    kind: Kind
    status: Literal["preparing", "active", "done", "failed"]
    error: str
    items: list[ItemOut]


class SessionSummary(BaseModel):
    id: int
    topic_id: int
    topic_title: str
    kind: Kind
    status: str
    answered: int
    total: int
    results: list[Result | None]


class SessionCreate(BaseModel):
    kind: Kind = "choice"


class AnswerIn(BaseModel):
    choice: int | None = None
    text: Annotated[str, StringConstraints(max_length=20_000)] | None = None


class Explanation(BaseModel):
    answer: str


def _item_out(item: sqlite3.Row, question: sqlite3.Row) -> ItemOut:
    payload = json.loads(question["payload"])
    answered = item["result"] is not None
    out = ItemOut(
        position=item["position"],
        prompt=question["prompt"],
        kind=question["kind"],
        answered=answered,
        result=item["result"],
    )
    if question["kind"] == "choice":
        options = payload["options"]
        out.options = [o["text"] for o in options]
        if answered:
            chosen = int(item["answer"])
            out.chosen = chosen
            out.correct_index = next(i for i, o in enumerate(options) if o["correct"])
            out.misconception = options[chosen]["misconception"] if 0 <= chosen < len(options) else ""
            out.explanation = payload.get("explanation", "")
            out.source = payload.get("source", "")
    else:
        out.instruction = payload.get("instruction", "")
        out.word_target = payload.get("word_target", 0)
        out.answer_text = item["answer"] or ""
        out.revision = item["revision"]
        if item["feedback"]:
            feedback = json.loads(item["feedback"])
            out.criteria_feedback = [Criterion(**c) for c in feedback.get("criteria", [])]
            out.annotations = [Annotation(**a) for a in feedback.get("annotations", [])]
    return out


def _own_session(conn: sqlite3.Connection, session_id: int, user: str) -> sqlite3.Row:
    session = row_or_404(conn, "quiz_sessions", session_id, "Quiz")
    if session["user"] != user:
        raise HTTPException(status_code=404, detail="Quiz not found")
    return session


def _session_out(conn: sqlite3.Connection, session: sqlite3.Row) -> SessionOut:
    topic = row_or_404(conn, "topics", session["topic_id"], "Topic")
    subject = subject_by_id(conn, topic["subject_id"])
    rows = conn.execute(
        "SELECT i.*, q.prompt, q.kind AS q_kind, q.payload FROM quiz_items i"
        " JOIN questions q ON q.id = i.question_id WHERE i.session_id = ? ORDER BY i.position",
        (session["id"],),
    ).fetchall()
    items = [
        _item_out(row, {"prompt": row["prompt"], "kind": row["q_kind"], "payload": row["payload"]})
        for row in rows
    ]
    return SessionOut(
        id=session["id"],
        topic_id=topic["id"],
        topic_title=topic["title"],
        subject_slug=subject["slug"],
        kind=session["kind"],
        status=session["status"],
        error=session["error"],
        items=items,
    )


@router.post("/topics/{topic_id}/quizzes", response_model=SessionOut, status_code=201)
def start_quiz(
    topic_id: int,
    body: SessionCreate,
    request: Request,
    user: User = Depends(current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> SessionOut:
    row_or_404(conn, "topics", topic_id, "Topic")
    # Starting again while the questions are still being written returns the waiting quiz,
    # so a second click or a return to the page does not cost a second model call.
    waiting = conn.execute(
        "SELECT * FROM quiz_sessions WHERE topic_id = ? AND user = ? AND kind = ? AND status = 'preparing'"
        " ORDER BY id DESC LIMIT 1",
        (topic_id, user.name, body.kind),
    ).fetchone()
    if waiting:
        return _session_out(conn, waiting)
    with conn:
        cursor = conn.execute(
            "INSERT INTO quiz_sessions (topic_id, user, kind) VALUES (?, ?, ?)",
            (topic_id, user.name, body.kind),
        )
        enqueue(conn, "prepare_quiz", session_id=int(cursor.lastrowid))
    wake_worker(request)
    return _session_out(conn, row_or_404(conn, "quiz_sessions", int(cursor.lastrowid), "Quiz"))


@router.get("/quizzes/{session_id}", response_model=SessionOut)
def get_quiz(
    session_id: int, user: User = Depends(current_user), conn: sqlite3.Connection = Depends(get_db)
) -> SessionOut:
    return _session_out(conn, _own_session(conn, session_id, user.name))


@router.get("/subjects/{slug}/quizzes", response_model=list[SessionSummary])
def recent_quizzes(
    slug: str, user: User = Depends(current_user), conn: sqlite3.Connection = Depends(get_db)
) -> list[SessionSummary]:
    """Recent quizzes of the subject, newest first. The first unfinished one is "Weitermachen"."""
    subject = subject_by_slug(conn, slug)
    sessions = conn.execute(
        "SELECT s.*, t.title FROM quiz_sessions s JOIN topics t ON t.id = s.topic_id"
        " WHERE t.subject_id = ? AND s.user = ? AND s.status != 'failed'"
        " ORDER BY s.id DESC LIMIT 10",
        (subject["id"], user.name),
    ).fetchall()
    summaries = []
    for s in sessions:
        results = [
            r["result"]
            for r in conn.execute(
                "SELECT result FROM quiz_items WHERE session_id = ? ORDER BY position", (s["id"],)
            )
        ]
        summaries.append(
            SessionSummary(
                id=s["id"],
                topic_id=s["topic_id"],
                topic_title=s["title"],
                kind=s["kind"],
                status=s["status"],
                answered=sum(1 for r in results if r is not None),
                total=len(results),
                results=results,
            )
        )
    return summaries


def _item(conn: sqlite3.Connection, session_id: int, position: int) -> sqlite3.Row:
    row = conn.execute(
        "SELECT i.*, q.prompt, q.kind AS q_kind, q.payload, q.topic_id FROM quiz_items i"
        " JOIN questions q ON q.id = i.question_id WHERE i.session_id = ? AND i.position = ?",
        (session_id, position),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Question not found")
    return row


def _finish_if_complete(conn: sqlite3.Connection, session_id: int) -> None:
    open_items = conn.execute(
        "SELECT COUNT(*) FROM quiz_items WHERE session_id = ? AND result IS NULL", (session_id,)
    ).fetchone()[0]
    if open_items == 0:
        conn.execute("UPDATE quiz_sessions SET status = 'done' WHERE id = ?", (session_id,))


def _text_result(criteria: list[dict]) -> str:
    if not criteria:
        return "partial"
    score = sum(
        1.0 if c["status"] == "solid" else 0.5 if c["status"] == "unsure" else 0 for c in criteria
    ) / len(criteria)
    return "correct" if score >= 0.8 else "partial" if score >= 0.4 else "wrong"


@router.post("/quizzes/{session_id}/items/{position}/answer", response_model=ItemOut)
def answer(
    session_id: int,
    position: int,
    body: AnswerIn,
    request: Request,
    user: User = Depends(current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> ItemOut:
    session = _own_session(conn, session_id, user.name)
    item = _item(conn, session_id, position)
    topic = row_or_404(conn, "topics", item["topic_id"], "Topic")
    payload = json.loads(item["payload"])
    now = datetime.now().isoformat(timespec="seconds")

    if item["q_kind"] == "choice":
        if item["result"] is not None:
            raise HTTPException(status_code=409, detail="Already answered")
        options = payload["options"]
        if body.choice is None or not 0 <= body.choice < len(options):
            raise HTTPException(status_code=422, detail="Invalid choice")
        correct = options[body.choice]["correct"]
        with conn:
            conn.execute(
                "UPDATE quiz_items SET answer = ?, result = ?, answered_at = ? WHERE id = ?",
                (str(body.choice), "correct" if correct else "wrong", now, item["id"]),
            )
            if not correct:
                right = next(o["text"] for o in options if o["correct"])
                learning.create_flashcard(
                    conn,
                    subject_id=topic["subject_id"],
                    topic_id=topic["id"],
                    user=user.name,
                    front=item["prompt"],
                    back=f"{right}\n\n{payload.get('explanation', '')}".strip(),
                    origin="answer",
                    origin_id=item["id"],
                )
            learning.record_practice(conn, user.name, topic["subject_id"])
            _finish_if_complete(conn, session["id"])
    else:
        text = (body.text or "").strip()
        if not text:
            raise HTTPException(status_code=422, detail="Empty answer")
        criteria = payload.get("criteria", [])
        prompt = (
            f"Aufgabe:\n{item['prompt']}\n{payload.get('instruction', '')}\n"
            f"Wortziel: {payload.get('word_target', '')}\n\n"
            "Kriterien:\n" + "\n".join(f"- {c}" for c in criteria) + f"\n\nText der Schülerin:\n\n{text}"
        )
        feedback = call_json(settings_of(request), "text_feedback", prompt)
        cleaned = {
            "criteria": [
                {"name": str(c.get("name", "")), "status": c.get("status")}
                for c in feedback.get("criteria", [])
                if isinstance(c, dict) and c.get("status") in ("solid", "unsure", "missing")
            ],
            "annotations": [
                {"quote": str(a.get("quote") or ""), "comment": str(a.get("comment") or "")}
                for a in feedback.get("annotations", [])
                if isinstance(a, dict) and a.get("comment")
            ][:6],
        }
        with conn:
            conn.execute(
                "UPDATE quiz_items SET answer = ?, result = ?, feedback = ?,"
                " revision = revision + 1, answered_at = ? WHERE id = ?",
                (text, _text_result(cleaned["criteria"]), json.dumps(cleaned), now, item["id"]),
            )
            learning.record_practice(conn, user.name, topic["subject_id"])
            _finish_if_complete(conn, session["id"])
    return _item_out(
        _item(conn, session_id, position),
        {"prompt": item["prompt"], "kind": item["q_kind"], "payload": item["payload"]},
    )


@router.post("/quizzes/{session_id}/items/{position}/explain", response_model=Explanation)
def explain(
    session_id: int,
    position: int,
    request: Request,
    user: User = Depends(current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> Explanation:
    _own_session(conn, session_id, user.name)
    item = _item(conn, session_id, position)
    payload = json.loads(item["payload"])
    if item["q_kind"] == "choice":
        options = payload["options"]
        right = next(o["text"] for o in options if o["correct"])
        chosen = options[int(item["answer"])]["text"] if item["answer"] is not None else "(keine)"
        prompt = (
            f"Frage:\n{item['prompt']}\n\nRichtige Antwort:\n{right}\n\n"
            f"Antwort der Schülerin:\n{chosen}\n\n"
            f"Bisherige Erklärung:\n{payload.get('explanation', '')}"
        )
    else:
        prompt = (
            f"Aufgabe:\n{item['prompt']}\n{payload.get('instruction', '')}\n\n"
            f"Text der Schülerin:\n{item['answer'] or '(noch keiner)'}\n\n"
            f"Rückmeldung bisher:\n{item['feedback']}"
        )
    return Explanation(answer=call(settings_of(request), "explain_answer", prompt).strip())


@router.post("/quizzes/{session_id}/items/{position}/similar", response_model=SessionOut)
def add_similar(
    session_id: int,
    position: int,
    request: Request,
    user: User = Depends(current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> SessionOut:
    """Append one more question like the given one to the quiz."""
    session = _own_session(conn, session_id, user.name)
    item = _item(conn, session_id, position)
    topic = row_or_404(conn, "topics", item["topic_id"], "Topic")
    ids = generate_questions(settings_of(request), conn, topic, session["kind"], 1, similar_to=item["prompt"])
    last = conn.execute(
        "SELECT MAX(position) FROM quiz_items WHERE session_id = ?", (session_id,)
    ).fetchone()[0]
    with conn:
        conn.execute(
            "INSERT INTO quiz_items (session_id, question_id, position) VALUES (?, ?, ?)",
            (session_id, ids[0], last + 1),
        )
        conn.execute("UPDATE quiz_sessions SET status = 'active' WHERE id = ?", (session_id,))
    return _session_out(conn, _own_session(conn, session_id, user.name))
