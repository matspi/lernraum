"""Subjects, exam dates and the topics of an exam."""

from __future__ import annotations

import sqlite3
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, StringConstraints

from lernraum import learning, storage
from lernraum.api.common import row_or_404, settings_of, subject_by_slug
from lernraum.auth import User, current_user
from lernraum.db import get_db

router = APIRouter(prefix="/subjects")

# A named marker color from the design tokens, or any color as #rrggbb.
Color = (
    Literal["yellow", "pink", "green", "blue", "orange"]
    | Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, pattern=r"^#[0-9a-fA-F]{6}$")]
)
CourseType = Literal["basic", "advanced"]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
GradeLevel = Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)]


class ExamOut(BaseModel):
    id: int
    title: str
    exam_date: date
    topic_ids: list[int]


class SubjectOut(BaseModel):
    id: int
    slug: str
    name: str
    color: Color
    course_type: CourseType
    grade_level: str
    material_count: int
    topic_count: int
    topics_not_solid: int
    exams: list[ExamOut]


class SubjectCreate(BaseModel):
    name: Name
    color: Color = "yellow"
    course_type: CourseType = "basic"
    grade_level: GradeLevel = ""


class SubjectUpdate(BaseModel):
    name: Name | None = None
    color: Color | None = None
    course_type: CourseType | None = None
    grade_level: GradeLevel | None = None


class ExamCreate(BaseModel):
    title: Title
    exam_date: date


class ExamTopics(BaseModel):
    topic_ids: list[int]


def subject_out(conn: sqlite3.Connection, row: sqlite3.Row, user: str) -> SubjectOut:
    exams = conn.execute(
        "SELECT id, title, exam_date FROM exams WHERE subject_id = ? ORDER BY exam_date, id",
        (row["id"],),
    ).fetchall()
    materials = conn.execute("SELECT COUNT(*) FROM materials WHERE subject_id = ?", (row["id"],)).fetchone()[
        0
    ]
    topic_ids = [r["id"] for r in conn.execute("SELECT id FROM topics WHERE subject_id = ?", (row["id"],))]
    not_solid = sum(
        1 for topic_id in topic_ids if learning.topic_status(conn, topic_id, user).status != "solid"
    )
    return SubjectOut(
        id=row["id"],
        slug=row["slug"],
        name=row["name"],
        color=row["color"],
        course_type=row["course_type"],
        grade_level=row["grade_level"],
        material_count=materials,
        topic_count=len(topic_ids),
        topics_not_solid=not_solid,
        exams=[
            ExamOut(
                id=e["id"],
                title=e["title"],
                exam_date=e["exam_date"],
                topic_ids=learning.exam_topic_ids(conn, e["id"]),
            )
            for e in exams
        ],
    )


@router.get("", response_model=list[SubjectOut])
def list_subjects(
    user: User = Depends(current_user), conn: sqlite3.Connection = Depends(get_db)
) -> list[SubjectOut]:
    rows = conn.execute("SELECT * FROM subjects ORDER BY name COLLATE NOCASE").fetchall()
    return [subject_out(conn, row, user.name) for row in rows]


@router.post("", response_model=SubjectOut, status_code=status.HTTP_201_CREATED)
def create_subject(
    body: SubjectCreate,
    request: Request,
    user: User = Depends(current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> SubjectOut:
    slug = storage.slugify(body.name)
    if not slug:
        raise HTTPException(status_code=422, detail="Name must contain letters or digits")
    try:
        with conn:
            conn.execute(
                "INSERT INTO subjects (slug, name, color, course_type, grade_level) VALUES (?, ?, ?, ?, ?)",
                (slug, body.name, body.color, body.course_type, body.grade_level),
            )
    except sqlite3.IntegrityError as error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Subject already exists") from error
    storage.ensure_subject_dirs(settings_of(request).data_dir, slug)
    return subject_out(conn, subject_by_slug(conn, slug), user.name)


@router.get("/{slug}", response_model=SubjectOut)
def get_subject(
    slug: str, user: User = Depends(current_user), conn: sqlite3.Connection = Depends(get_db)
) -> SubjectOut:
    return subject_out(conn, subject_by_slug(conn, slug), user.name)


@router.patch("/{slug}", response_model=SubjectOut)
def update_subject(
    slug: str,
    body: SubjectUpdate,
    user: User = Depends(current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> SubjectOut:
    """The slug stays when the name changes: it names the content folder on disk."""
    row = subject_by_slug(conn, slug)
    changes = body.model_dump(exclude_none=True)
    if changes:
        assignments = ", ".join(f"{column} = ?" for column in changes)
        with conn:
            conn.execute(f"UPDATE subjects SET {assignments} WHERE id = ?", (*changes.values(), row["id"]))
    return subject_out(conn, subject_by_slug(conn, slug), user.name)


@router.post("/{slug}/exams", response_model=SubjectOut, status_code=status.HTTP_201_CREATED)
def add_exam(
    slug: str,
    body: ExamCreate,
    user: User = Depends(current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> SubjectOut:
    row = subject_by_slug(conn, slug)
    with conn:
        conn.execute(
            "INSERT INTO exams (subject_id, title, exam_date) VALUES (?, ?, ?)",
            (row["id"], body.title, body.exam_date.isoformat()),
        )
    return subject_out(conn, row, user.name)


exams_router = APIRouter(prefix="/exams")


@exams_router.delete("/{exam_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_exam(
    exam_id: int, _: User = Depends(current_user), conn: sqlite3.Connection = Depends(get_db)
) -> Response:
    row_or_404(conn, "exams", exam_id, "Exam")
    with conn:
        conn.execute("DELETE FROM exams WHERE id = ?", (exam_id,))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@exams_router.put("/{exam_id}/topics", response_model=list[int])
def set_exam_topics(
    exam_id: int,
    body: ExamTopics,
    _: User = Depends(current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> list[int]:
    exam = row_or_404(conn, "exams", exam_id, "Exam")
    valid = {
        r["id"] for r in conn.execute("SELECT id FROM topics WHERE subject_id = ?", (exam["subject_id"],))
    }
    with conn:
        conn.execute("DELETE FROM exam_topics WHERE exam_id = ?", (exam_id,))
        for topic_id in body.topic_ids:
            if topic_id in valid:
                conn.execute(
                    "INSERT OR IGNORE INTO exam_topics (exam_id, topic_id) VALUES (?, ?)", (exam_id, topic_id)
                )
    return learning.exam_topic_ids(conn, exam_id)
