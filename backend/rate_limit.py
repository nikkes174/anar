from __future__ import annotations

import hashlib
import hmac
from pathlib import Path

from database import open_connection


def consume_rate_limit(
    database_path: str | Path,
    *,
    scope: str,
    subject: str,
    secret: str,
    limit: int,
    window_seconds: int,
    now: int,
) -> bool:
    subject_hash = hmac.new(secret.encode("utf-8"), subject.encode("utf-8"), hashlib.sha256).hexdigest()
    window_start = now - (now % window_seconds)
    with open_connection(database_path) as connection:
        connection.execute("BEGIN IMMEDIATE")
        try:
            row = connection.execute(
                "SELECT window_start, attempts FROM rate_limits WHERE scope = ? AND subject_hash = ?",
                (scope, subject_hash),
            ).fetchone()
            if row and row["window_start"] == window_start and row["attempts"] >= limit:
                connection.commit()
                return False
            if row and row["window_start"] == window_start:
                connection.execute(
                    "UPDATE rate_limits SET attempts = attempts + 1 WHERE scope = ? AND subject_hash = ?",
                    (scope, subject_hash),
                )
            else:
                connection.execute(
                    "INSERT INTO rate_limits(scope, subject_hash, window_start, attempts) VALUES (?, ?, ?, 1) "
                    "ON CONFLICT(scope, subject_hash) DO UPDATE SET window_start = excluded.window_start, attempts = 1",
                    (scope, subject_hash, window_start),
                )
            connection.execute("DELETE FROM rate_limits WHERE window_start < ?", (window_start - 86400,))
            connection.commit()
            return True
        except Exception:
            if connection.in_transaction:
                connection.rollback()
            raise
