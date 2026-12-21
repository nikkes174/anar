from __future__ import annotations

import hashlib
import hmac
import secrets
import time
from pathlib import Path

from database import open_connection


SESSION_COOKIE = "anar_admin_session"
LOGIN_NONCE_COOKIE = "anar_admin_login_nonce"


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def login_csrf_token(nonce: str, secret: str) -> str:
    return hmac.new(secret.encode("utf-8"), f"admin-login:{nonce}".encode("utf-8"), hashlib.sha256).hexdigest()


def valid_login_csrf(nonce: str | None, supplied: str | None, secret: str) -> bool:
    if not nonce or not supplied:
        return False
    return hmac.compare_digest(login_csrf_token(nonce, secret), supplied)


def create_admin_session(database_path: str | Path, admin_id: int, ttl_seconds: int) -> tuple[str, str, int]:
    session_token = secrets.token_urlsafe(48)
    csrf_token = secrets.token_urlsafe(32)
    now = int(time.time())
    expires_at = now + ttl_seconds
    with open_connection(database_path) as connection:
        connection.execute(
            "INSERT INTO admin_sessions(admin_id, token_hash, csrf_token, expires_at, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (admin_id, token_hash(session_token), csrf_token, expires_at, now),
        )
        connection.execute("DELETE FROM admin_sessions WHERE expires_at <= ?", (now,))
    return session_token, csrf_token, expires_at


def find_admin_session(database_path: str | Path, session_token: str | None) -> dict | None:
    if not session_token:
        return None
    now = int(time.time())
    with open_connection(database_path) as connection:
        row = connection.execute(
            "SELECT s.id AS session_id, s.admin_id, s.csrf_token, s.expires_at, u.username "
            "FROM admin_sessions AS s JOIN admin_users AS u ON u.id = s.admin_id "
            "WHERE s.token_hash = ? AND s.expires_at > ? AND u.is_active = 1",
            (token_hash(session_token), now),
        ).fetchone()
        if row:
            return dict(row)
        connection.execute("DELETE FROM admin_sessions WHERE token_hash = ?", (token_hash(session_token),))
    return None


def revoke_admin_session(database_path: str | Path, session_token: str) -> None:
    with open_connection(database_path) as connection:
        connection.execute("DELETE FROM admin_sessions WHERE token_hash = ?", (token_hash(session_token),))
