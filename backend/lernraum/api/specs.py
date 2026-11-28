"""Specs: curriculum and exam regulations, the yardstick of a subject."""

from __future__ import annotations

import shutil
import sqlite3
from typing import Literal
from urllib.parse import urlparse

import httpx
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile
from pydantic import BaseModel

from lernraum import files, storage
from lernraum.api.common import row_or_404, settings_of, subject_by_id, subject_by_slug, wake_worker
from lernraum.auth import User, current_user
from lernraum.db import get_db
from lernraum.jobs import enqueue

router = APIRouter(dependencies=[Depends(current_user)])


class SpecOut(BaseModel):
    id: int
    title: str
    source_url: str
    status: Literal["queued", "ready", "failed"]
    error: str
    page_count: int
    created_at: str


def _out(row: sqlite3.Row) -> SpecOut:
    return SpecOut(
        id=row["id"],
        title=row["title"],
        source_url=row["source_url"],
        status=row["status"],
        error=row["error"],
        page_count=row["page_count"],
        created_at=row["created_at"],
    )


@router.get("/subjects/{slug}/specs", response_model=list[SpecOut])
def list_specs(slug: str, conn: sqlite3.Connection = Depends(get_db)) -> list[SpecOut]:
    subject = subject_by_slug(conn, slug)
    rows = conn.execute("SELECT * FROM specs WHERE subject_id = ? ORDER BY id", (subject["id"],)).fetchall()
    return [_out(row) for row in rows]


def _download(url: str, max_bytes: int) -> bytes:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise HTTPException(status_code=422, detail="Only http and https links are supported")
    try:
        with httpx.stream("GET", url, follow_redirects=True, timeout=60) as response:
            if response.status_code != 200:
                raise HTTPException(
                    status_code=422, detail=f"Download failed with status {response.status_code}"
                )
            data = bytearray()
            for chunk in response.iter_bytes():
                data += chunk
                if len(data) > max_bytes:
                    raise HTTPException(status_code=413, detail="File is too large")
    except httpx.HTTPError as error:
        raise HTTPException(status_code=422, detail=f"Download failed: {error}") from error
    if not bytes(data[:5]) == b"%PDF-":
        raise HTTPException(status_code=415, detail="The link does not point to a PDF")
    return bytes(data)


@router.post("/subjects/{slug}/specs", response_model=SpecOut, status_code=201)
def add_spec(
    slug: str,
    request: Request,
    title: str = Form(..., min_length=1, max_length=160),
    url: str | None = Form(None),
    upload: UploadFile | None = File(None),
    user: User = Depends(current_user),
    conn: sqlite3.Connection = Depends(get_db),
) -> SpecOut:
    """Either a PDF upload or a link to a PDF. Links are fetched by the server, admins only."""
    subject = subject_by_slug(conn, slug)
    settings = settings_of(request)
    if (upload is None) == (not url):
        raise HTTPException(status_code=422, detail="Send either a file or a link")
    if url and not user.is_admin:
        raise HTTPException(status_code=403, detail="Only admins can import links")
    if upload is not None and not (upload.filename or "").lower().endswith(".pdf"):
        raise HTTPException(status_code=415, detail="Specs must be PDF files")
    with conn:
        cursor = conn.execute(
            "INSERT INTO specs (subject_id, title, source_url) VALUES (?, ?, ?)",
            (subject["id"], title.strip(), url or ""),
        )
        spec_id = int(cursor.lastrowid)
        conn.execute("UPDATE specs SET folder = ? WHERE id = ?", (str(spec_id), spec_id))
    folder = storage.spec_dir(settings.data_dir, subject["slug"], str(spec_id))
    try:
        if upload is not None:
            files.save_uploads([upload], folder / "original", settings.max_upload_bytes * 4)
        else:
            data = _download(url or "", settings.max_upload_bytes * 4)
            (folder / "original").mkdir(parents=True, exist_ok=True)
            (folder / "original" / "01.pdf").write_bytes(data)
    except HTTPException:
        with conn:
            conn.execute("DELETE FROM specs WHERE id = ?", (spec_id,))
        shutil.rmtree(folder, ignore_errors=True)
        raise
    with conn:
        enqueue(conn, "ingest_spec", spec_id=spec_id)
    wake_worker(request)
    return _out(row_or_404(conn, "specs", spec_id, "Spec"))


@router.delete("/specs/{spec_id}", status_code=204)
def delete_spec(spec_id: int, request: Request, conn: sqlite3.Connection = Depends(get_db)) -> Response:
    row = row_or_404(conn, "specs", spec_id, "Spec")
    subject = subject_by_id(conn, row["subject_id"])
    with conn:
        conn.execute("DELETE FROM specs WHERE id = ?", (spec_id,))
    shutil.rmtree(
        storage.spec_dir(settings_of(request).data_dir, subject["slug"], row["folder"]), ignore_errors=True
    )
    return Response(status_code=204)


@router.post("/subjects/{slug}/specs/derive-topics", status_code=202)
def derive_topics(slug: str, request: Request, conn: sqlite3.Connection = Depends(get_db)) -> dict:
    subject = subject_by_slug(conn, slug)
    with conn:
        job_id = enqueue(conn, "derive_spec_topics", subject_id=subject["id"])
    wake_worker(request)
    return {"job_id": job_id}
