"""Flashcards with fixed review intervals."""

from __future__ import annotations

import sqlite3
from datetime import date, datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, StringConstraints

from lernraum import learning
from lernraum.api.common import row_or_404, subject_by_slug
from lernraum.auth import User, current_user
from lernraum.db import get_db

router = APIRouter(dependencies=[Depends(current_user)])

Rating = Literal["again", "unsure", "known"]
CardText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]


class CardOut(BaseModel):
    id: int
    topic_id: int | None
    topic_title: str
    front: str
    back: str
    origin: Literal["answer", "note", "manual"]
    note_id: int | None
    due_date: str
    last_rating: Rating | None


class Summary(BaseModel):
    due: int
    total: int
    latest: CardOut | None
    # ISO dates of the current week (Monday first) with practice of this user in the subject.
    practiced_days: list[str]
    week: list[str]
    intervals: dict[str, int]


class ReviewIn(BaseModel):
    rating: Rating


class CardUpdate(BaseModel):
    front: CardText
    back: CardText


def _out(conn: sqlite3.Connection, row: sqlite3.Row) -> CardOut:
    title = ""
    if row["topic_id"] is not None:
        topic = conn.execute("SELECT title FROM topics WHERE id = ?", (row["topic_id"],)).fetchone()
        title = topic["title"] if topic else ""
    return CardOut(
        id=row["id"],
        topic_id=row["topic_id"],
        topic_title=title,
        front=row["front"],
        back=row["back"],
        origin=row["origin"],
        note_id=row["origin_id"] if row["origin"] == "note" else None,
        due_date=row["due_date"],
        last_rating=row["last_rating"],
    )


@router.get("/subjects/{slug}/flashcards/summary", response_model=Summary)
def summary(
    slug: str, user: User = Depends(current_user), conn: sqlite3.Connection = Depends(get_db)
) -> Summary:
    subject = subject_by_slug(conn, slug)
    due = learning.due_flashcards(conn, subject["id"], user.name)
    total = conn.execute(
        "SELECT COUNT(*) FROM flashcards WHERE subject_id = ? AND user = ?", (subject["id"], user.name)
    ).fetchone()[0]
    latest = conn.execute(
        "SELECT * FROM flashcards WHERE subject_id = ? AND user = ? ORDER BY id DESC LIMIT 1",
        (subject["id"], user.name),
    ).fetchone()
    monday = date.today() - timedelta(days=date.today().weekday())
    week = [(monday + timedelta(days=offset)).isoformat() for offset in range(7)]
    practiced = [
        r["day"]
        for r in conn.execute(
            "SELECT day FROM practice_days WHERE user = ? AND subject_id = ? AND day BETWEEN ? AND ?",
            (user.name, subject["id"], week[0], week[-1]),
        )
    ]
    return Summary(
        due=len(due),
        total=total,
        latest=_out(conn, latest) if latest else None,
        practiced_days=practiced,
        week=week,
        intervals=learning.FLASHCARD_INTERVALS,
    )


@router.get("/subjects/{slug}/flashcards/due", response_model=list[CardOut])
def due_cards(
    slug: str, user: User = Depends(current_user), conn: sqlite3.Connection = Depends(get_db)
) -> list[CardOut]:
    subject = subject_by_slug(conn, slug)
    return [_out(conn, row) for row in learning.due_flashcards(conn, subject["id"], user.name)]


def _own(conn: sqlite3.Connection, card_id: int, user: str) -> sqlite3.Row:
    card = row_or_404(conn, "flashcards", card_id, "Flashcard")
    if card["user"] != user:
        raise HTTPException(status_code=404, detail="Flashcard not found")
    return card


@router.post("/flashcards/{card_id}/review", response_model=CardOut)
def review(
    card_id: int,
    body: ReviewIn,
    user: User = Depends(current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> CardOut:
    card = _own(conn, card_id, user.name)
    days = learning.FLASHCARD_INTERVALS[body.rating]
    with conn:
        conn.execute(
            "UPDATE flashcards SET interval_days = ?, due_date = ?, last_rating = ?,"
            " last_reviewed_at = ? WHERE id = ?",
            (
                days,
                (date.today() + timedelta(days=days)).isoformat(),
                body.rating,
                datetime.now().isoformat(timespec="seconds"),
                card_id,
            ),
        )
        learning.record_practice(conn, user.name, card["subject_id"])
    return _out(conn, _own(conn, card_id, user.name))


@router.patch("/flashcards/{card_id}", response_model=CardOut)
def update_card(
    card_id: int,
    body: CardUpdate,
    user: User = Depends(current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> CardOut:
    _own(conn, card_id, user.name)
    with conn:
        conn.execute(
            "UPDATE flashcards SET front = ?, back = ? WHERE id = ?", (body.front, body.back, card_id)
        )
    return _out(conn, _own(conn, card_id, user.name))


@router.delete("/flashcards/{card_id}", status_code=204)
def delete_card(
    card_id: int, user: User = Depends(current_user), conn: sqlite3.Connection = Depends(get_db)
) -> Response:
    _own(conn, card_id, user.name)
    with conn:
        conn.execute("DELETE FROM flashcards WHERE id = ?", (card_id,))
    return Response(status_code=204)
