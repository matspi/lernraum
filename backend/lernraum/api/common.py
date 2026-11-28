"""Lookups and helpers shared by the routers."""

from __future__ import annotations

import sqlite3

from fastapi import HTTPException, Request, status

from lernraum.config import Settings


def settings_of(request: Request) -> Settings:
    return request.app.state.settings


def wake_worker(request: Request) -> None:
    worker = getattr(request.app.state, "worker", None)
    if worker is not None:
        worker.wake()


def not_found(what: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{what} not found")


def subject_by_slug(conn: sqlite3.Connection, slug: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM subjects WHERE slug = ?", (slug,)).fetchone()
    if row is None:
        raise not_found("Subject")
    return row


def subject_by_id(conn: sqlite3.Connection, subject_id: int) -> sqlite3.Row:
    return conn.execute("SELECT * FROM subjects WHERE id = ?", (subject_id,)).fetchone()


def row_or_404(conn: sqlite3.Connection, table: str, row_id: int, what: str) -> sqlite3.Row:
    # table comes from code, never from the request.
    row = conn.execute(f"SELECT * FROM {table} WHERE id = ?", (row_id,)).fetchone()
    if row is None:
        raise not_found(what)
    return row
