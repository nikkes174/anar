from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


def connect(database_path: str | Path) -> sqlite3.Connection:
    raw_path = str(database_path)
    if raw_path != ":memory:":
        Path(raw_path).parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(raw_path, timeout=8, isolation_level=None)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 8000")
    return connection


@contextmanager
def open_connection(database_path: str | Path) -> Iterator[sqlite3.Connection]:
    connection = connect(database_path)
    try:
        yield connection
    finally:
        connection.close()


def enable_wal(database_path: str | Path) -> None:
    if str(database_path) == ":memory:":
        return
    with open_connection(database_path) as connection:
        connection.execute("PRAGMA journal_mode = WAL").fetchone()
