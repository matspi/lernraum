"""Topics, topic texts and questions about a marked passage."""

from __future__ import annotations

import sqlite3
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, StringConstraints

from lernraum import learning, storage
from lernraum.api.common import row_or_404, settings_of, subject_by_id, subject_by_slug, wake_worker
from lernraum.auth import User, current_user
from lernraum.db import get_db
from lernraum.jobs import enqueue
from lernraum.llm.base import LlmError
from lernraum.llm.service import call, call_json
from lernraum.processing import upsert_topic

router = APIRouter(dependencies=[Depends(current_user)])

Status = Literal["open", "new", "solid", "unsure", "weak"]
TopicTitle = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


class TopicOut(BaseModel):
    id: int
    slug: str
    title: str
    spec_reference: str
    in_specs: bool
    material_count: int
    text_status: Literal["none", "queued", "ready", "failed"]
    status: Status
    last_correct: float
    last_answered: int


class NoteOut(BaseModel):
    id: int
    quote: str
    question: str
    answer: str
    block_index: int
    has_flashcard: bool


class MaterialRef(BaseModel):
    id: int
    title: str


class TopicDetail(TopicOut):
    subject_slug: str
    text: str
    text_error: str
    notes: list[NoteOut]
    materials: list[MaterialRef]
    position: int
    total: int
    previous_id: int | None
    next_id: int | None


class TopicCreate(BaseModel):
    title: TopicTitle


class TopicUpdate(BaseModel):
    title: TopicTitle


class NoteCreate(BaseModel):
    quote: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
    block_index: int = 0


class CardDraftIn(BaseModel):
    quote: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=2000)]


CardSide = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]


class CardDraft(BaseModel):
    front: str
    back: str


class CardCreate(BaseModel):
    front: CardSide
    back: CardSide


class SubjectQuestion(BaseModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class Answer(BaseModel):
    answer: str


def topic_out(conn: sqlite3.Connection, row: sqlite3.Row, user: str) -> TopicOut:
    material_count = conn.execute(
        "SELECT COUNT(*) FROM material_topics WHERE topic_id = ?", (row["id"],)
    ).fetchone()[0]
    status = learning.topic_status(conn, row["id"], user)
    return TopicOut(
        id=row["id"],
        slug=row["slug"],
        title=row["title"],
        spec_reference=row["spec_reference"],
        in_specs=bool(row["in_specs"]),
        material_count=material_count,
        text_status=row["text_status"],
        status=status.status,
        last_correct=status.correct,
        last_answered=status.answered,
    )


@router.get("/subjects/{slug}/topics", response_model=list[TopicOut])
def list_topics(
    slug: str, user: User = Depends(current_user), conn: sqlite3.Connection = Depends(get_db)
) -> list[TopicOut]:
    subject = subject_by_slug(conn, slug)
    rows = conn.execute(
        "SELECT * FROM topics WHERE subject_id = ? ORDER BY title COLLATE NOCASE", (subject["id"],)
    ).fetchall()
    return [topic_out(conn, row, user.name) for row in rows]


@router.post("/subjects/{slug}/topics", response_model=TopicOut, status_code=201)
def create_topic(
    slug: str,
    body: TopicCreate,
    user: User = Depends(current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> TopicOut:
    subject = subject_by_slug(conn, slug)
    with conn:
        topic_id = upsert_topic(conn, subject["id"], body.title)
    if topic_id is None:
        raise HTTPException(status_code=422, detail="Invalid title")
    return topic_out(conn, row_or_404(conn, "topics", topic_id, "Topic"), user.name)


def _ordered_ids(conn: sqlite3.Connection, subject_id: int, user: str) -> list[int]:
    """Order used for "Thema N von M": topics of the next exam, otherwise all topics."""
    exam = learning.next_exam(conn, subject_id)
    ids = learning.exam_topic_ids(conn, exam["id"]) if exam else []
    if not ids:
        ids = [r["id"] for r in conn.execute("SELECT id FROM topics WHERE subject_id = ?", (subject_id,))]
    titles = {
        r["id"]: r["title"]
        for r in conn.execute("SELECT id, title FROM topics WHERE subject_id = ?", (subject_id,))
    }
    return sorted(ids, key=lambda i: titles.get(i, "").lower())


def _detail(request: Request, conn: sqlite3.Connection, row: sqlite3.Row, user: str) -> TopicDetail:
    subject = subject_by_id(conn, row["subject_id"])
    text = storage.read_text(storage.topic_path(settings_of(request).data_dir, subject["slug"], row["slug"]))
    notes = conn.execute(
        "SELECT n.*, EXISTS (SELECT 1 FROM flashcards f WHERE f.origin = 'note'"
        " AND f.origin_id = n.id) AS has_card FROM notes n WHERE n.topic_id = ? AND n.user = ?"
        " ORDER BY n.id",
        (row["id"], user),
    ).fetchall()
    materials = conn.execute(
        "SELECT m.id, m.title FROM materials m JOIN material_topics mt ON mt.material_id = m.id"
        " WHERE mt.topic_id = ? ORDER BY m.id",
        (row["id"],),
    ).fetchall()
    order = _ordered_ids(conn, subject["id"], user)
    position = order.index(row["id"]) if row["id"] in order else -1
    return TopicDetail(
        **topic_out(conn, row, user).model_dump(),
        subject_slug=subject["slug"],
        text=text,
        text_error=row["text_error"],
        notes=[
            NoteOut(
                id=n["id"],
                quote=n["quote"],
                question=n["question"],
                answer=n["answer"],
                block_index=n["block_index"],
                has_flashcard=bool(n["has_card"]),
            )
            for n in notes
        ],
        materials=[MaterialRef(id=m["id"], title=m["title"]) for m in materials],
        position=position + 1,
        total=len(order),
        previous_id=order[position - 1] if position > 0 else None,
        next_id=order[position + 1] if 0 <= position < len(order) - 1 else None,
    )


@router.get("/topics/{topic_id}", response_model=TopicDetail)
def get_topic(
    topic_id: int,
    request: Request,
    user: User = Depends(current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> TopicDetail:
    row = row_or_404(conn, "topics", topic_id, "Topic")
    if row["text_status"] == "none":
        # The text is written the first time somebody opens the topic.
        with conn:
            conn.execute("UPDATE topics SET text_status = 'queued' WHERE id = ?", (topic_id,))
            enqueue(conn, "topic_text", topic_id=topic_id)
        wake_worker(request)
        row = row_or_404(conn, "topics", topic_id, "Topic")
    return _detail(request, conn, row, user.name)


@router.post("/topics/{topic_id}/text", response_model=TopicDetail)
def regenerate_text(
    topic_id: int,
    request: Request,
    user: User = Depends(current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> TopicDetail:
    row_or_404(conn, "topics", topic_id, "Topic")
    with conn:
        conn.execute("UPDATE topics SET text_status = 'queued', text_error = '' WHERE id = ?", (topic_id,))
        enqueue(conn, "topic_text", topic_id=topic_id)
    wake_worker(request)
    return _detail(request, conn, row_or_404(conn, "topics", topic_id, "Topic"), user.name)


@router.patch("/topics/{topic_id}", response_model=TopicOut)
def rename_topic(
    topic_id: int,
    body: TopicUpdate,
    user: User = Depends(current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> TopicOut:
    """Only the title changes. The slug names the text file and stays."""
    row_or_404(conn, "topics", topic_id, "Topic")
    with conn:
        conn.execute("UPDATE topics SET title = ? WHERE id = ?", (body.title, topic_id))
    return topic_out(conn, row_or_404(conn, "topics", topic_id, "Topic"), user.name)


@router.delete("/topics/{topic_id}", status_code=204)
def delete_topic(topic_id: int, request: Request, conn: sqlite3.Connection = Depends(get_db)) -> Response:
    row = row_or_404(conn, "topics", topic_id, "Topic")
    subject = subject_by_id(conn, row["subject_id"])
    with conn:
        conn.execute("DELETE FROM topics WHERE id = ?", (topic_id,))
    storage.topic_path(settings_of(request).data_dir, subject["slug"], row["slug"]).unlink(missing_ok=True)
    return Response(status_code=204)


@router.post("/topics/{topic_id}/notes", response_model=NoteOut, status_code=201)
def ask_about_passage(
    topic_id: int,
    body: NoteCreate,
    request: Request,
    user: User = Depends(current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> NoteOut:
    row = row_or_404(conn, "topics", topic_id, "Topic")
    subject = subject_by_id(conn, row["subject_id"])
    settings = settings_of(request)
    text = storage.read_text(storage.topic_path(settings.data_dir, subject["slug"], row["slug"]))
    prompt = (
        f"Fach: {subject['name']}\nThema: {row['title']}\n\nThementext:\n\n{text}\n\n"
        f"Markierte Stelle:\n\n{body.quote}\n\nFrage:\n\n{body.question}"
    )
    answer = call(settings, "answer_note", prompt).strip()
    with conn:
        cursor = conn.execute(
            "INSERT INTO notes (topic_id, user, quote, question, answer, block_index)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (topic_id, user.name, body.quote, body.question, answer, body.block_index),
        )
        learning.record_practice(conn, user.name, subject["id"])
    return NoteOut(
        id=int(cursor.lastrowid),
        quote=body.quote,
        question=body.question,
        answer=answer,
        block_index=body.block_index,
        has_flashcard=False,
    )


def _own_note(conn: sqlite3.Connection, note_id: int, user: str) -> sqlite3.Row:
    note = row_or_404(conn, "notes", note_id, "Note")
    if note["user"] != user:
        raise HTTPException(status_code=404, detail="Note not found")
    return note


@router.delete("/notes/{note_id}", status_code=204)
def delete_note(
    note_id: int, user: User = Depends(current_user), conn: sqlite3.Connection = Depends(get_db)
) -> Response:
    _own_note(conn, note_id, user.name)
    with conn:
        conn.execute("DELETE FROM notes WHERE id = ?", (note_id,))
    return Response(status_code=204)


@router.post("/notes/{note_id}/flashcard", status_code=201)
def note_to_flashcard(
    note_id: int, user: User = Depends(current_user), conn: sqlite3.Connection = Depends(get_db)
) -> dict:
    note = _own_note(conn, note_id, user.name)
    topic = row_or_404(conn, "topics", note["topic_id"], "Topic")
    with conn:
        card_id = learning.create_flashcard(
            conn,
            subject_id=topic["subject_id"],
            topic_id=topic["id"],
            user=user.name,
            front=note["question"],
            back=note["answer"],
            origin="note",
            origin_id=note["id"],
        )
    return {"created": card_id is not None}


@router.post("/topics/{topic_id}/flashcard-draft", response_model=CardDraft)
def draft_flashcard(
    topic_id: int,
    body: CardDraftIn,
    request: Request,
    user: User = Depends(current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> CardDraft:
    """Front and back proposed for a marked passage. Nothing is stored until the learner saves it."""
    row = row_or_404(conn, "topics", topic_id, "Topic")
    subject = subject_by_id(conn, row["subject_id"])
    settings = settings_of(request)
    text = storage.read_text(storage.topic_path(settings.data_dir, subject["slug"], row["slug"]))
    prompt = (
        f"Fach: {subject['name']}\nThema: {row['title']}\n\nThementext:\n\n{text}\n\n"
        f"Markierte Stelle:\n\n{body.quote}"
    )
    draft = call_json(settings, "flashcard_draft", prompt)
    front, back = str(draft.get("front") or "").strip(), str(draft.get("back") or "").strip()
    if not front or not back:
        raise LlmError("The answer has no front or back")
    return CardDraft(front=front, back=back)


@router.post("/topics/{topic_id}/flashcards", status_code=201)
def create_flashcard(
    topic_id: int,
    body: CardCreate,
    user: User = Depends(current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict:
    row = row_or_404(conn, "topics", topic_id, "Topic")
    with conn:
        card_id = learning.create_flashcard(
            conn,
            subject_id=row["subject_id"],
            topic_id=row["id"],
            user=user.name,
            front=body.front,
            back=body.back,
            origin="manual",
            origin_id=None,
        )
    return {"id": card_id}


@router.post("/subjects/{slug}/ask", response_model=Answer)
def ask_subject(
    slug: str,
    body: SubjectQuestion,
    request: Request,
    user: User = Depends(current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> Answer:
    """Free question to the learning assistant of a subject."""
    subject = subject_by_slug(conn, slug)
    settings = settings_of(request)
    topics = "\n".join(
        f"- {r['title']}"
        for r in conn.execute(
            "SELECT title FROM topics WHERE subject_id = ? ORDER BY title", (subject["id"],)
        )
    )
    material = learning.material_excerpts(
        conn, settings.data_dir, subject["slug"], None, limit_per_file=6_000, limit_total=40_000
    )
    prompt = (
        f"Fach: {subject['name']}\n\nThemen:\n{topics or '(keine)'}\n\n"
        f"Material:\n\n{material or '(kein Material)'}\n\nFrage:\n\n{body.question}"
    )
    answer = call(settings, "ask_subject", prompt).strip()
    with conn:
        learning.record_practice(conn, user.name, subject["id"])
    return Answer(answer=answer)
