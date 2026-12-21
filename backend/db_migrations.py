from __future__ import annotations

import re
import sqlite3
import time
from pathlib import Path

from database import enable_wal, open_connection


MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "migrations"
MIGRATION_NAME = re.compile(r"^(\d{3})_[a-z0-9_]+\.sql$")


def _enable_wal_when_unlocked(database_path: str | Path) -> None:
    deadline = time.monotonic() + 8
    while True:
        try:
            enable_wal(database_path)
            return
        except sqlite3.OperationalError as error:
            if "locked" not in str(error).lower() and "busy" not in str(error).lower():
                raise
            if time.monotonic() >= deadline:
                raise
            time.sleep(0.05)


def _statements(source: str):
    pending = ""
    for line in source.splitlines():
        pending += line + "\n"
        if sqlite3.complete_statement(pending):
            statement = pending.strip()
            if statement:
                yield statement
            pending = ""
    if pending.strip():
        raise ValueError("SQL-миграция содержит незавершённую инструкцию")


def migrate_database(database_path: str | Path, migrations_dir: Path = MIGRATIONS_DIR) -> list[str]:
    _enable_wal_when_unlocked(database_path)
    applied_now: list[str] = []
    with open_connection(database_path) as connection:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations ("
            "version TEXT PRIMARY KEY, applied_at INTEGER NOT NULL)"
        )
        files = []
        for path in migrations_dir.iterdir():
            match = MIGRATION_NAME.fullmatch(path.name)
            if match and path.is_file():
                files.append((int(match.group(1)), path))
        files.sort(key=lambda item: item[0])
        versions = [version for version, _ in files]
        if len(versions) != len(set(versions)):
            raise ValueError("Найдены миграции с повторяющимися версиями")

        for version, path in files:
            version_text = f"{version:03d}"
            connection.execute("BEGIN IMMEDIATE")
            try:
                exists = connection.execute(
                    "SELECT 1 FROM schema_migrations WHERE version = ?", (version_text,)
                ).fetchone()
                if exists:
                    connection.commit()
                    continue
                for statement in _statements(path.read_text(encoding="utf-8")):
                    connection.execute(statement)
                connection.execute(
                    "INSERT INTO schema_migrations(version, applied_at) VALUES (?, unixepoch())",
                    (version_text,),
                )
                connection.commit()
                applied_now.append(version_text)
            except Exception:
                connection.rollback()
                raise
    return applied_now
