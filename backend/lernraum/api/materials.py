"""Material: uploads of the learner, read by a model, assigned to topics."""

from __future__ import annotations

import re
import shutil
import sqlite3
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, StringConstraints

from lernraum import files, storage
from lernraum.api.common import row_or_404, settings_of, subject_by_id, subject_by_slug, wake_worker
from lernraum.auth import current_user
from lernraum.db import get_db
from lernraum.jobs import enqueue
from lernraum.processing import refresh_topic_texts

router = APIRouter(dependencies=[Depends(current_user)])

Kind = Literal["notes", "worksheet", "exam", "book", "other"]
_ORIGINAL_NAME = re.compile(r"^\d{2}\.(jpg|jpeg|png|webp|pdf)$")


class TopicRef(BaseModel):
    id: int
    title: str


class MaterialOut(BaseModel):
    id: int
    title: str
    kind: Kind
    source_type: Literal["photo", "pdf"]
    status: Literal["queued", "ready", "failed"]
    error: str
    page_count: int
    created_at: str
    topics: list[TopicRef]
    uncertain_count: int


class Reading(BaseModel):
    index: int
    read: str
    alternative: str


class MaterialDetail(MaterialOut):
    text: str
    files: list[str]
    uncertain: list[Reading]


class MaterialUpdate(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)] | None = (
        None
    )
    kind: Kind | None = None
    topic_ids: list[int] | None = None


class TextUpdate(BaseModel):
    text: Annotated[str, StringConstraints(max_length=500_000)]


class ReadingChoice(BaseModel):
    value: Annotated[str, StringConstraints(max_length=500)]


def _folder(request: Request, conn: sqlite3.Connection, material: sqlite3.Row):
    subject = subject_by_id(conn, material["subject_id"])
    return storage.material_dir(settings_of(request).data_dir, subject["slug"], material["folder"])


def _topics(conn: sqlite3.Connection, material_id: int) -> list[TopicRef]:
    rows = conn.execute(
        "SELECT t.id, t.title FROM topics t JOIN material_topics mt ON mt.topic_id = t.id"
        " WHERE mt.material_id = ? ORDER BY t.title",
        (material_id,),
    ).fetchall()
    return [TopicRef(id=r["id"], title=r["title"]) for r in rows]


def _out(request: Request, conn: sqlite3.Connection, row: sqlite3.Row) -> MaterialOut:
    text = storage.read_text(_folder(request, conn, row) / "text.md")
    return MaterialOut(
        id=row["id"],
        title=row["title"],
        kind=row["kind"],
        source_type=row["source_type"],
        status=row["status"],
        error=row["error"],
        page_count=row["page_count"],
        created_at=row["created_at"],
        topics=_topics(conn, row["id"]),
        uncertain_count=len(files.uncertain_readings(text)),
    )


def _detail(request: Request, conn: sqlite3.Connection, row: sqlite3.Row) -> MaterialDetail:
    folder = _folder(request, conn, row)
    text = storage.read_text(folder / "text.md")
    return MaterialDetail(
        **_out(request, conn, row).model_dump(),
        text=text,
        files=[path.name for path in storage.originals(folder)],
        uncertain=[Reading(**r) for r in files.uncertain_readings(text)],
    )


@router.get("/subjects/{slug}/materials", response_model=list[MaterialOut])
def list_materials(
    slug: str, request: Request, conn: sqlite3.Connection = Depends(get_db)
) -> list[MaterialOut]:
    subject = subject_by_slug(conn, slug)
    rows = conn.execute(
        "SELECT * FROM materials WHERE subject_id = ? ORDER BY created_at DESC, id DESC",
        (subject["id"],),
    ).fetchall()
    return [_out(request, conn, row) for row in rows]


@router.post("/subjects/{slug}/materials", response_model=MaterialOut, status_code=201)
def upload_material(
    slug: str,
    request: Request,
    upload: list[UploadFile] = File(...),
    kind: Kind = Form("other"),
    topic_id: int | None = Form(None),
    conn: sqlite3.Connection = Depends(get_db),
) -> MaterialOut:
    """One upload is one material, also when it has several pages (photos of a notebook)."""
    subject = subject_by_slug(conn, slug)
    settings = settings_of(request)
    pdf = any((u.filename or "").lower().endswith(".pdf") for u in upload)
    if pdf and len(upload) > 1:
        raise HTTPException(status_code=422, detail="Upload one PDF at a time")
    title = f"Upload vom {datetime.now():%d.%m.%Y %H:%M}"
    with conn:
        cursor = conn.execute(
            "INSERT INTO materials (subject_id, title, kind, source_type) VALUES (?, ?, ?, ?)",
            (subject["id"], title, kind, "pdf" if pdf else "photo"),
        )
        material_id = int(cursor.lastrowid)
        conn.execute("UPDATE materials SET folder = ? WHERE id = ?", (str(material_id), material_id))
    folder = storage.material_dir(settings.data_dir, subject["slug"], str(material_id))
    try:
        files.save_uploads(upload, folder / "original", settings.max_upload_bytes)
    except HTTPException:
        with conn:
            conn.execute("DELETE FROM materials WHERE id = ?", (material_id,))
        shutil.rmtree(folder, ignore_errors=True)
        raise
    with conn:
        if topic_id is not None:
            conn.execute(
                "INSERT OR IGNORE INTO material_topics (material_id, topic_id)"
                " SELECT ?, id FROM topics WHERE id = ? AND subject_id = ?",
                (material_id, topic_id, subject["id"]),
            )
        enqueue(conn, "ingest_material", material_id=material_id)
    wake_worker(request)
    return _out(request, conn, row_or_404(conn, "materials", material_id, "Material"))


@router.get("/materials/{material_id}", response_model=MaterialDetail)
def get_material(
    material_id: int, request: Request, conn: sqlite3.Connection = Depends(get_db)
) -> MaterialDetail:
    return _detail(request, conn, row_or_404(conn, "materials", material_id, "Material"))


@router.get("/materials/{material_id}/files/{name}")
def get_material_file(
    material_id: int, name: str, request: Request, conn: sqlite3.Connection = Depends(get_db)
) -> FileResponse:
    if not _ORIGINAL_NAME.match(name):
        raise HTTPException(status_code=404, detail="File not found")
    row = row_or_404(conn, "materials", material_id, "Material")
    path = _folder(request, conn, row) / "original" / name
    if not path.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(path)


@router.patch("/materials/{material_id}", response_model=MaterialDetail)
def update_material(
    material_id: int, body: MaterialUpdate, request: Request, conn: sqlite3.Connection = Depends(get_db)
) -> MaterialDetail:
    row = row_or_404(conn, "materials", material_id, "Material")
    with conn:
        if body.title is not None:
            conn.execute(
                "UPDATE materials SET title = ?, title_is_auto = 0 WHERE id = ?", (body.title, material_id)
            )
        if body.kind is not None:
            conn.execute("UPDATE materials SET kind = ? WHERE id = ?", (body.kind, material_id))
        if body.topic_ids is not None:
            before = {t.id for t in _topics(conn, material_id)}
            conn.execute("DELETE FROM material_topics WHERE material_id = ?", (material_id,))
            for topic_id in body.topic_ids:
                conn.execute(
                    "INSERT OR IGNORE INTO material_topics (material_id, topic_id)"
                    " SELECT ?, id FROM topics WHERE id = ? AND subject_id = ?",
                    (material_id, topic_id, row["subject_id"]),
                )
            after = {t.id for t in _topics(conn, material_id)}
            refresh_topic_texts(conn, sorted(before ^ after))
    wake_worker(request)
    return _detail(request, conn, row_or_404(conn, "materials", material_id, "Material"))


@router.put("/materials/{material_id}/text", response_model=MaterialDetail)
def update_material_text(
    material_id: int, body: TextUpdate, request: Request, conn: sqlite3.Connection = Depends(get_db)
) -> MaterialDetail:
    row = row_or_404(conn, "materials", material_id, "Material")
    storage.write_text(_folder(request, conn, row) / "text.md", body.text)
    return _detail(request, conn, row)


@router.post("/materials/{material_id}/readings/{index}", response_model=MaterialDetail)
def resolve_reading(
    material_id: int,
    index: int,
    body: ReadingChoice,
    request: Request,
    conn: sqlite3.Connection = Depends(get_db),
) -> MaterialDetail:
    row = row_or_404(conn, "materials", material_id, "Material")
    path = _folder(request, conn, row) / "text.md"
    try:
        text = files.resolve_uncertain_reading(storage.read_text(path), index, body.value)
    except IndexError as error:
        raise HTTPException(status_code=404, detail="Reading not found") from error
    storage.write_text(path, text)
    return _detail(request, conn, row)


@router.post("/materials/{material_id}/reingest", response_model=MaterialDetail)
def reingest_material(
    material_id: int, request: Request, conn: sqlite3.Connection = Depends(get_db)
) -> MaterialDetail:
    row = row_or_404(conn, "materials", material_id, "Material")
    with conn:
        conn.execute("UPDATE materials SET status = 'queued', error = '' WHERE id = ?", (material_id,))
        enqueue(conn, "ingest_material", material_id=material_id, skip_assign=True)
    wake_worker(request)
    return _detail(request, conn, row_or_404(conn, "materials", row["id"], "Material"))


@router.delete("/materials/{material_id}", status_code=204)
def delete_material(
    material_id: int, request: Request, conn: sqlite3.Connection = Depends(get_db)
) -> Response:
    row = row_or_404(conn, "materials", material_id, "Material")
    folder = _folder(request, conn, row)
    topic_ids = [t.id for t in _topics(conn, material_id)]
    with conn:
        conn.execute("DELETE FROM materials WHERE id = ?", (material_id,))
        refresh_topic_texts(conn, topic_ids)
    shutil.rmtree(folder, ignore_errors=True)
    wake_worker(request)
    return Response(status_code=204)
