"""Mock exams: generated for printing, written on paper, uploaded for correction.

The print view in the frontend turns the Markdown into a page the browser prints or
saves as PDF. The solution is only released once a submission has been uploaded.
"""

from __future__ import annotations

import shutil
import sqlite3
from typing import Literal

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field

from lernraum import files, learning, storage
from lernraum.api.common import row_or_404, settings_of, subject_by_id, subject_by_slug, wake_worker
from lernraum.auth import User, current_user
from lernraum.db import get_db
from lernraum.jobs import enqueue

router = APIRouter(dependencies=[Depends(current_user)])

Status = Literal["queued", "ready", "submitted", "corrected", "failed"]


class MockExamOut(BaseModel):
    id: int
    number: int
    subject_slug: str
    subject_name: str
    duration_minutes: int
    status: Status
    error: str
    created_at: str


class MockExamDetail(MockExamOut):
    tasks: str
    solution: str
    correction: str
    submission_files: int


class MockExamCreate(BaseModel):
    duration_minutes: int = Field(default=45, ge=10, le=300)
    # Empty: the topics of the next exam, or all topics of the subject.
    topic_ids: list[int] = []


def _out(conn: sqlite3.Connection, row: sqlite3.Row) -> MockExamOut:
    subject = subject_by_id(conn, row["subject_id"])
    return MockExamOut(
        id=row["id"],
        number=row["number"],
        subject_slug=subject["slug"],
        subject_name=subject["name"],
        duration_minutes=row["duration_minutes"],
        status=row["status"],
        error=row["error"],
        created_at=row["created_at"],
    )


def _own(conn: sqlite3.Connection, exam_id: int, user: str) -> sqlite3.Row:
    row = row_or_404(conn, "mock_exams", exam_id, "Mock exam")
    if row["user"] != user:
        raise HTTPException(status_code=404, detail="Mock exam not found")
    return row


@router.get("/subjects/{slug}/mock-exams", response_model=list[MockExamOut])
def list_mock_exams(
    slug: str, user: User = Depends(current_user), conn: sqlite3.Connection = Depends(get_db)
) -> list[MockExamOut]:
    subject = subject_by_slug(conn, slug)
    rows = conn.execute(
        "SELECT * FROM mock_exams WHERE subject_id = ? AND user = ? ORDER BY number DESC",
        (subject["id"], user.name),
    ).fetchall()
    return [_out(conn, row) for row in rows]


@router.post("/subjects/{slug}/mock-exams", response_model=MockExamOut, status_code=201)
def create_mock_exam(
    slug: str,
    body: MockExamCreate,
    request: Request,
    user: User = Depends(current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> MockExamOut:
    subject = subject_by_slug(conn, slug)
    topic_ids = body.topic_ids
    if not topic_ids:
        exam = learning.next_exam(conn, subject["id"])
        topic_ids = learning.exam_topic_ids(conn, exam["id"]) if exam else []
    with conn:
        number = conn.execute(
            "SELECT COALESCE(MAX(number), 0) + 1 FROM mock_exams WHERE subject_id = ?", (subject["id"],)
        ).fetchone()[0]
        cursor = conn.execute(
            "INSERT INTO mock_exams (subject_id, number, user, duration_minutes) VALUES (?, ?, ?, ?)",
            (subject["id"], number, user.name, body.duration_minutes),
        )
        enqueue(conn, "mock_exam", mock_exam_id=int(cursor.lastrowid), topic_ids=topic_ids)
    wake_worker(request)
    return _out(conn, row_or_404(conn, "mock_exams", int(cursor.lastrowid), "Mock exam"))


@router.get("/mock-exams/{exam_id}", response_model=MockExamDetail)
def get_mock_exam(
    exam_id: int,
    request: Request,
    user: User = Depends(current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> MockExamDetail:
    row = _own(conn, exam_id, user.name)
    subject = subject_by_id(conn, row["subject_id"])
    folder = storage.mock_exam_dir(settings_of(request).data_dir, subject["slug"], row["number"])
    released = row["status"] in ("submitted", "corrected")
    return MockExamDetail(
        **_out(conn, row).model_dump(),
        tasks=storage.read_text(folder / "tasks.md"),
        solution=storage.read_text(folder / "solution.md") if released else "",
        correction=storage.read_text(folder / "correction.md"),
        submission_files=len(storage.originals(folder / "submission")),
    )


@router.post("/mock-exams/{exam_id}/submission", response_model=MockExamOut)
def submit(
    exam_id: int,
    request: Request,
    upload: list[UploadFile] = File(...),
    user: User = Depends(current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> MockExamOut:
    row = _own(conn, exam_id, user.name)
    if row["status"] not in ("ready", "submitted", "corrected"):
        raise HTTPException(status_code=409, detail="Mock exam is not ready")
    subject = subject_by_id(conn, row["subject_id"])
    settings = settings_of(request)
    submission = storage.mock_exam_dir(settings.data_dir, subject["slug"], row["number"]) / "submission"
    shutil.rmtree(submission, ignore_errors=True)
    files.save_uploads(upload, submission / "original", settings.max_upload_bytes)
    with conn:
        conn.execute("UPDATE mock_exams SET status = 'submitted', error = '' WHERE id = ?", (exam_id,))
        enqueue(conn, "correct_mock_exam", mock_exam_id=exam_id, correction=True)
        learning.record_practice(conn, user.name, subject["id"])
    wake_worker(request)
    return _out(conn, _own(conn, exam_id, user.name))
