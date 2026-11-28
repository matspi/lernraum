"""Background jobs, stored in the jobs table and processed one at a time.

Model calls for uploads, topic texts, question sets and mock exams take from a few
seconds to minutes. Requests enqueue a job and return; the frontend polls the
status of the affected entity. A single worker thread processes jobs in order.
"""

from __future__ import annotations

import json
import logging
import threading
from collections.abc import Callable
from typing import Any

from lernraum.config import Settings
from lernraum.db import connect

log = logging.getLogger(__name__)

Handler = Callable[[Settings, dict[str, Any]], None]
FailureHook = Callable[[Settings, dict[str, Any], str], None]

_handlers: dict[str, tuple[Handler, FailureHook | None]] = {}


def handler(kind: str, on_failure: FailureHook | None = None) -> Callable[[Handler], Handler]:
    def register(function: Handler) -> Handler:
        _handlers[kind] = (function, on_failure)
        return function

    return register


def enqueue(conn, kind: str, **payload: Any) -> int:
    cursor = conn.execute("INSERT INTO jobs (kind, payload) VALUES (?, ?)", (kind, json.dumps(payload)))
    return int(cursor.lastrowid)


def requeue_interrupted(settings: Settings) -> None:
    """Jobs that were running when the process stopped are started again."""
    conn = connect(settings.db_path)
    try:
        with conn:
            conn.execute("UPDATE jobs SET status = 'queued' WHERE status = 'running'")
    finally:
        conn.close()


def run_next(settings: Settings) -> bool:
    """Process the oldest queued job. Returns False when there was none."""
    conn = connect(settings.db_path)
    try:
        with conn:
            row = conn.execute(
                "UPDATE jobs SET status = 'running'"
                " WHERE id = (SELECT id FROM jobs WHERE status = 'queued' ORDER BY id LIMIT 1)"
                " RETURNING id, kind, payload"
            ).fetchone()
    finally:
        conn.close()
    if row is None:
        return False

    payload = json.loads(row["payload"])
    function, on_failure = _handlers[row["kind"]]
    status, error = "done", ""
    try:
        function(settings, payload)
    except Exception as exc:  # noqa: BLE001 - a failed job must not stop the worker
        status, error = "failed", str(exc) or repr(exc)
        log.exception("Job %s (%s) failed", row["id"], row["kind"])
        if on_failure is not None:
            try:
                on_failure(settings, payload, error)
            except Exception:  # noqa: BLE001
                log.exception("Failure hook of job %s failed", row["id"])

    conn = connect(settings.db_path)
    try:
        with conn:
            conn.execute(
                "UPDATE jobs SET status = ?, error = ?, finished_at = datetime('now') WHERE id = ?",
                (status, error[:1000], row["id"]),
            )
    finally:
        conn.close()
    return True


def run_pending(settings: Settings) -> int:
    count = 0
    while run_next(settings):
        count += 1
    return count


class Worker:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, name="lernraum-jobs", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()
        self._thread.join(timeout=5)

    def wake(self) -> None:
        self._wake.set()

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                worked = run_next(self.settings)
            except Exception:  # noqa: BLE001
                log.exception("Job worker error")
                worked = False
            if not worked:
                self._wake.wait(timeout=5)
                self._wake.clear()
