import sqlite3
from pathlib import Path

import pytest

from lernraum.db import connect, migrate


def _write(directory: Path, name: str, content: str) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / name).write_text(content, encoding="utf-8")


def test_shipped_migrations_apply_once(tmp_path: Path) -> None:
    db_path = tmp_path / "lernraum.db"
    first = migrate(db_path, tmp_path)
    assert first and first[0] == "001_init"
    assert migrate(db_path, tmp_path) == []
    assert not (tmp_path / "backups").exists()


def test_new_migration_is_applied_after_a_backup(tmp_path: Path) -> None:
    migrations = tmp_path / "migrations"
    data_dir = tmp_path / "data"
    db_path = data_dir / "lernraum.db"
    _write(migrations, "001_init.sql", "CREATE TABLE notes (id INTEGER PRIMARY KEY, body TEXT);")
    assert migrate(db_path, data_dir, migrations) == ["001_init"]
    conn = connect(db_path)
    with conn:
        conn.execute("INSERT INTO notes (body) VALUES ('keep me')")
    conn.close()

    _write(
        migrations,
        "002_add_author.sql",
        "-- adds the author\nALTER TABLE notes ADD COLUMN author TEXT NOT NULL DEFAULT '';\n"
        "CREATE INDEX notes_author ON notes (author);",
    )
    assert migrate(db_path, data_dir, migrations) == ["002_add_author"]

    conn = connect(db_path)
    assert conn.execute("SELECT body, author FROM notes").fetchone()["body"] == "keep me"
    conn.close()
    backup = data_dir / "backups" / "lernraum-before-002_add_author.db"
    assert backup.is_file()
    old = connect(backup)
    columns = {row["name"] for row in old.execute("PRAGMA table_info(notes)")}
    old.close()
    assert columns == {"id", "body"}


def test_failing_migration_rolls_back_completely(tmp_path: Path) -> None:
    migrations = tmp_path / "migrations"
    db_path = tmp_path / "lernraum.db"
    _write(migrations, "001_init.sql", "CREATE TABLE notes (id INTEGER PRIMARY KEY);")
    migrate(db_path, tmp_path, migrations)
    _write(
        migrations,
        "002_broken.sql",
        "CREATE TABLE half_done (id INTEGER PRIMARY KEY);\nALTER TABLE missing ADD COLUMN x TEXT;",
    )
    with pytest.raises(sqlite3.OperationalError):
        migrate(db_path, tmp_path, migrations)
    conn = connect(db_path)
    tables = {row["name"] for row in conn.execute("SELECT name FROM sqlite_master")}
    versions = {row["version"] for row in conn.execute("SELECT version FROM schema_migrations")}
    conn.close()
    assert "half_done" not in tables
    assert versions == {"001_init"}


def test_python_migration_can_change_files_on_disk(tmp_path: Path) -> None:
    migrations = tmp_path / "migrations"
    data_dir = tmp_path / "data"
    db_path = data_dir / "lernraum.db"
    _write(migrations, "001_init.sql", "CREATE TABLE subjects (slug TEXT PRIMARY KEY);")
    migrate(db_path, data_dir, migrations)
    (data_dir / "subjects" / "mathematik" / "exams").mkdir(parents=True)
    conn = connect(db_path)
    with conn:
        conn.execute("INSERT INTO subjects (slug) VALUES ('mathematik')")
    conn.close()

    _write(
        migrations,
        "002_rename_folder.py",
        "def upgrade(conn, data_dir):\n"
        "    for row in conn.execute('SELECT slug FROM subjects').fetchall():\n"
        "        old = data_dir / 'subjects' / row['slug'] / 'exams'\n"
        "        if old.is_dir():\n"
        "            old.rename(old.with_name('mock-exams'))\n",
    )
    assert migrate(db_path, data_dir, migrations) == ["002_rename_folder"]
    assert (data_dir / "subjects" / "mathematik" / "mock-exams").is_dir()


def test_database_newer_than_code_is_refused(tmp_path: Path) -> None:
    migrations = tmp_path / "migrations"
    db_path = tmp_path / "lernraum.db"
    _write(migrations, "001_init.sql", "CREATE TABLE notes (id INTEGER PRIMARY KEY);")
    _write(migrations, "002_more.sql", "CREATE TABLE more (id INTEGER PRIMARY KEY);")
    migrate(db_path, tmp_path, migrations)
    (migrations / "002_more.sql").unlink()
    with pytest.raises(RuntimeError, match="newer than this code"):
        migrate(db_path, tmp_path, migrations)
