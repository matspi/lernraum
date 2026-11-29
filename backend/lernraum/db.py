"""SQLite access and forward-only migrations.

Migrations live in ``lernraum/migrations`` and are applied in file name order at startup.
Two kinds are supported:

* ``NNN_name.sql``: plain SQL, executed inside one transaction.
* ``NNN_name.py``: a module with ``upgrade(conn, data_dir)``. Use this when the change
  also touches the content folders on disk, which SQL alone cannot migrate.

Applied versions are recorded in ``schema_migrations``. Before pending migrations run
against an existing database, a copy is written to ``<data_dir>/backups``.
"""

from __future__ import annotations

import importlib.util
import sqlite3
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from fastapi import Request

MIGRATIONS_DIR = Path(__file__).parent / "migrations"


@dataclass(frozen=True)
class Migration:
    version: str
    path: Path


def connect(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_db(request: Request) -> Iterator[sqlite3.Connection]:
    """FastAPI dependency: one connection per request."""
    conn = connect(request.app.state.settings.db_path)
    try:
        yield conn
    finally:
        conn.close()


def discover_migrations(migrations_dir: Path = MIGRATIONS_DIR) -> list[Migration]:
    files = [
        path
        for path in migrations_dir.iterdir()
        if path.suffix in {".sql", ".py"} and path.name[:3].isdigit()
    ]
    migrations = [Migration(version=path.stem, path=path) for path in sorted(files)]
    numbers = [m.version[:3] for m in migrations]
    if len(numbers) != len(set(numbers)):
        raise RuntimeError("Duplicate migration number in " + str(migrations_dir))
    return migrations


def applied_versions(conn: sqlite3.Connection) -> set[str]:
    conn.execute(
        "CREATE TABLE IF NOT EXISTS schema_migrations ("
        " version TEXT PRIMARY KEY,"
        " applied_at TEXT NOT NULL DEFAULT (datetime('now')))"
    )
    return {row["version"] for row in conn.execute("SELECT version FROM schema_migrations")}


def _backup(conn: sqlite3.Connection, data_dir: Path, before_version: str) -> Path:
    backup_dir = data_dir / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    target = backup_dir / f"lernraum-before-{before_version}.db"
    with sqlite3.connect(target) as copy:
        conn.backup(copy)
    copy.close()
    return target


def _apply(conn: sqlite3.Connection, migration: Migration, data_dir: Path) -> None:
    # isolation_level None: transactions are controlled explicitly, so DDL is covered too.
    # Foreign keys are off while a migration runs, so that a table can be rebuilt
    # (create, copy, drop, rename) without the drop cascading into other tables.
    # The pragma has no effect inside a transaction, hence before BEGIN; the check
    # before COMMIT makes sure the result is consistent.
    conn.execute("PRAGMA foreign_keys = OFF")
    conn.execute("BEGIN IMMEDIATE")
    try:
        if migration.path.suffix == ".sql":
            for statement in _split_sql(migration.path.read_text(encoding="utf-8")):
                conn.execute(statement)
        else:
            spec = importlib.util.spec_from_file_location(
                f"lernraum.migrations.m{migration.version}", migration.path
            )
            if spec is None or spec.loader is None:
                raise RuntimeError(f"Cannot load migration {migration.path}")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            module.upgrade(conn, data_dir)
        violations = conn.execute("PRAGMA foreign_key_check").fetchall()
        if violations:
            raise RuntimeError(f"Migration {migration.version} breaks foreign keys: {violations[:5]}")
        conn.execute("INSERT INTO schema_migrations (version) VALUES (?)", (migration.version,))
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise
    finally:
        conn.execute("PRAGMA foreign_keys = ON")


def _split_sql(script: str) -> list[str]:
    """Split a migration script into statements. Uses SQLite's own completeness check."""
    statements: list[str] = []
    buffer = ""
    for line in script.splitlines(keepends=True):
        buffer += line
        if sqlite3.complete_statement(buffer):
            statement = buffer.strip()
            if statement and not _is_comment_only(statement):
                statements.append(statement)
            buffer = ""
    if buffer.strip() and not _is_comment_only(buffer):
        raise RuntimeError("Migration ends with an incomplete SQL statement")
    return statements


def _is_comment_only(text: str) -> bool:
    return all(not line.strip() or line.strip().startswith("--") for line in text.splitlines())


def migrate(db_path: Path, data_dir: Path, migrations_dir: Path = MIGRATIONS_DIR) -> list[str]:
    """Apply all pending migrations. Returns the versions applied in this run."""
    data_dir.mkdir(parents=True, exist_ok=True)
    conn = connect(db_path)
    conn.isolation_level = None
    try:
        conn.execute("PRAGMA journal_mode = WAL")
        applied = applied_versions(conn)
        known = discover_migrations(migrations_dir)
        unknown = applied - {m.version for m in known}
        if unknown:
            raise RuntimeError(
                "Database is newer than this code. Unknown migrations: " + ", ".join(sorted(unknown))
            )
        pending = [m for m in known if m.version not in applied]
        if pending and applied:
            _backup(conn, data_dir, pending[0].version)
        for migration in pending:
            _apply(conn, migration, data_dir)
        return [m.version for m in pending]
    finally:
        conn.close()
