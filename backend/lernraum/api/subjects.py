"""Subjects and their exam dates."""

from __future__ import annotations

import sqlite3
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, StringConstraints

from lernraum import storage
from lernraum.auth import current_user
from lernraum.db import get_db

router = APIRouter(prefix="/subjects", dependencies=[Depends(current_user)])

Color = Literal["yellow", "pink", "green", "blue", "orange"]
CourseType = Literal["basic", "advanced"]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
GradeLevel = Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)]


class ExamOut(BaseModel):
    id: int
    title: str
    exam_date: date


class SubjectOut(BaseModel):
    id: int
    slug: str
    name: str
    color: Color
    course_type: CourseType
    grade_level: str
    material_count: int
    exams: list[ExamOut]


class SubjectCreate(BaseModel):
    name: Name
    color: Color = "yellow"
    course_type: CourseType = "basic"
    grade_level: GradeLevel = ""


class ExamCreate(BaseModel):
    title: Title
    exam_date: date


def _subject_out(conn: sqlite3.Connection, row: sqlite3.Row, request: Request) -> SubjectOut:
    exams = conn.execute(
        "SELECT id, title, exam_date FROM exams WHERE subject_id = ? ORDER BY exam_date, id",
        (row["id"],),
    ).fetchall()
    return SubjectOut(
        id=row["id"],
        slug=row["slug"],
        name=row["name"],
        color=row["color"],
        course_type=row["course_type"],
        grade_level=row["grade_level"],
        material_count=storage.count_material(request.app.state.settings.data_dir, row["slug"]),
        exams=[ExamOut(id=e["id"], title=e["title"], exam_date=e["exam_date"]) for e in exams],
    )


def _get_row(conn: sqlite3.Connection, slug: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM subjects WHERE slug = ?", (slug,)).fetchone()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subject not found")
    return row


@router.get("", response_model=list[SubjectOut])
def list_subjects(request: Request, conn: sqlite3.Connection = Depends(get_db)) -> list[SubjectOut]:
    rows = conn.execute("SELECT * FROM subjects ORDER BY name COLLATE NOCASE").fetchall()
    return [_subject_out(conn, row, request) for row in rows]


@router.post("", response_model=SubjectOut, status_code=status.HTTP_201_CREATED)
def create_subject(
    body: SubjectCreate, request: Request, conn: sqlite3.Connection = Depends(get_db)
) -> SubjectOut:
    slug = storage.slugify(body.name)
    if not slug:
        raise HTTPException(
            status_code=422,
            detail="Name must contain letters or digits",
        )
    try:
        with conn:
            conn.execute(
                "INSERT INTO subjects (slug, name, color, course_type, grade_level)"
                " VALUES (?, ?, ?, ?, ?)",
                (slug, body.name, body.color, body.course_type, body.grade_level),
            )
    except sqlite3.IntegrityError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Subject already exists"
        ) from error
    storage.ensure_subject_dirs(request.app.state.settings.data_dir, slug)
    return _subject_out(conn, _get_row(conn, slug), request)


@router.get("/{slug}", response_model=SubjectOut)
def get_subject(
    slug: str, request: Request, conn: sqlite3.Connection = Depends(get_db)
) -> SubjectOut:
    return _subject_out(conn, _get_row(conn, slug), request)


@router.post("/{slug}/exams", response_model=SubjectOut, status_code=status.HTTP_201_CREATED)
def add_exam(
    slug: str,
    body: ExamCreate,
    request: Request,
    conn: sqlite3.Connection = Depends(get_db),
) -> SubjectOut:
    row = _get_row(conn, slug)
    with conn:
        conn.execute(
            "INSERT INTO exams (subject_id, title, exam_date) VALUES (?, ?, ?)",
            (row["id"], body.title, body.exam_date.isoformat()),
        )
    return _subject_out(conn, row, request)
