from __future__ import annotations

import secrets
import sqlite3

from flask import Blueprint, current_app, g, jsonify, request
from werkzeug.security import check_password_hash

from backend.admin.auth import (
    LOGIN_NONCE_COOKIE,
    SESSION_COOKIE,
    create_admin_session,
    find_admin_session,
    login_csrf_token,
    revoke_admin_session,
    valid_login_csrf,
)
from backend.admin.service import (
    appointment_detail,
    cancel_appointment,
    create_slots,
    dashboard,
    delete_slot,
    list_appointments,
    schedule,
    update_slot,
)
from backend.booking.time_utils import parse_date, utc_now
from backend.booking.validators import SQLITE_INTEGER_MAX, require_object, sqlite_identifier
from backend.errors import APIError
from backend.rate_limit import consume_rate_limit
from backend.security import client_ip, origin_is_allowed
from database import open_connection


admin_api = Blueprint("admin_api", __name__, url_prefix="/api/admin")


def current_admin():
    return find_admin_session(current_app.config["DATABASE_PATH"], request.cookies.get(SESSION_COOKIE))


def require_admin(*, modifying: bool = False) -> dict:
    try:
        session = current_admin()
    except sqlite3.OperationalError as error:
        raise APIError("Сервис временно недоступен. Попробуйте позже", 503) from error
    if not session:
        raise APIError("Требуется авторизация", 401)
    if modifying:
        supplied = request.headers.get("X-CSRF-Token", "")
        if not supplied or supplied != session["csrf_token"] or not origin_is_allowed(current_app, "admin"):
            raise APIError("Проверка безопасности не пройдена", 403)
    g.admin_session = session
    return session


def _zone():
    from config import Settings

    zone = Settings.load(current_app.config).timezone()
    if zone is None:
        raise APIError("Часовой пояс расписания не настроен", 503)
    return zone


def _json_body() -> dict:
    try:
        return require_object(request.get_json(silent=True))
    except ValueError as error:
        raise APIError(str(error), 400) from error


def _handle_database_error(error: sqlite3.OperationalError) -> APIError:
    return APIError("Сервис временно недоступен. Попробуйте позже", 503)


@admin_api.get("/auth/csrf")
def issue_login_csrf():
    nonce = secrets.token_urlsafe(32)
    response = jsonify({"csrf_token": login_csrf_token(nonce, current_app.config["SECRET_KEY"])})
    response.set_cookie(
        LOGIN_NONCE_COOKIE,
        nonce,
        httponly=True,
        secure=current_app.config["SESSION_COOKIE_SECURE"],
        samesite="Strict",
        path="/",
        max_age=600,
    )
    return response


@admin_api.post("/auth/login")
def login():
    nonce = request.cookies.get(LOGIN_NONCE_COOKIE)
    if not valid_login_csrf(nonce, request.headers.get("X-CSRF-Token"), current_app.config["SECRET_KEY"]):
        raise APIError("Проверка безопасности не пройдена", 403)
    ip = request.remote_addr or "unknown"
    try:
        allowed = consume_rate_limit(
            current_app.config["DATABASE_PATH"],
            scope="admin-login",
            subject=client_ip(current_app, ip, request.headers.get("X-Forwarded-For")),
            secret=current_app.config["SECRET_KEY"],
            limit=5,
            window_seconds=900,
            now=utc_now(),
        )
    except sqlite3.OperationalError as error:
        raise _handle_database_error(error) from error
    if not allowed:
        raise APIError("Слишком много попыток входа. Попробуйте позже", 429)

    data = _json_body()
    username = data.get("username")
    password = data.get("password")
    if not isinstance(username, str) or not 3 <= len(username.strip()) <= 64 or not isinstance(password, str) or not 1 <= len(password) <= 256:
        raise APIError("Проверьте логин и пароль", 400)
    try:
        with open_connection(current_app.config["DATABASE_PATH"]) as connection:
            admin = connection.execute(
                "SELECT id, username, password_hash FROM admin_users WHERE username = ? COLLATE NOCASE AND is_active = 1",
                (username.strip(),),
            ).fetchone()
        if not admin or not check_password_hash(admin["password_hash"], password):
            raise APIError("Неверный логин или пароль", 401)
        token, csrf, expires_at = create_admin_session(
            current_app.config["DATABASE_PATH"],
            admin["id"],
            current_app.config["ADMIN_SESSION_TTL_SECONDS"],
        )
    except sqlite3.OperationalError as error:
        raise _handle_database_error(error) from error
    response = jsonify({"username": admin["username"], "csrf_token": csrf, "expires_at": expires_at})
    response.set_cookie(
        SESSION_COOKIE,
        token,
        httponly=True,
        secure=current_app.config["SESSION_COOKIE_SECURE"],
        samesite="Strict",
        path="/",
        max_age=current_app.config["ADMIN_SESSION_TTL_SECONDS"],
    )
    response.delete_cookie(LOGIN_NONCE_COOKIE, path="/", secure=current_app.config["SESSION_COOKIE_SECURE"], samesite="Strict")
    return response


@admin_api.get("/auth/me")
def me():
    session = require_admin()
    return jsonify({
        "username": session["username"],
        "csrf_token": session["csrf_token"],
        "timezone": current_app.config["CLINIC_TIMEZONE"],
    })


@admin_api.post("/auth/logout")
def logout():
    require_admin(modifying=True)
    token = request.cookies.get(SESSION_COOKIE, "")
    revoke_admin_session(current_app.config["DATABASE_PATH"], token)
    response = jsonify({"success": True})
    response.delete_cookie(SESSION_COOKIE, path="/", secure=current_app.config["SESSION_COOKIE_SECURE"], httponly=True, samesite="Strict")
    return response


@admin_api.get("/dashboard")
def dashboard_data():
    require_admin()
    try:
        return jsonify(dashboard(current_app.config["DATABASE_PATH"], _zone()))
    except sqlite3.OperationalError as error:
        raise _handle_database_error(error) from error
    except ValueError as error:
        raise APIError(str(error), 400) from error


@admin_api.get("/schedule")
def schedule_data():
    require_admin()
    try:
        start = parse_date(request.args.get("from"))
        end = parse_date(request.args.get("to"))
        result = schedule(current_app.config["DATABASE_PATH"], start, end, _zone())
    except ValueError as error:
        raise APIError(str(error), 400) from error
    except sqlite3.OperationalError as error:
        raise _handle_database_error(error) from error
    return jsonify(result)


@admin_api.post("/slots")
def add_slot():
    session = require_admin(modifying=True)
    data = _json_body()
    data = {**data, "mode": "single"}
    try:
        created = create_slots(current_app.config["DATABASE_PATH"], data, session["admin_id"], _zone())
    except ValueError as error:
        raise APIError(str(error), 400) from error
    except LookupError as error:
        raise APIError({"conflicts": error.args[0]}, 409) from error
    except sqlite3.OperationalError as error:
        raise _handle_database_error(error) from error
    return jsonify({"slots": created}), 201


@admin_api.post("/slots/bulk")
def add_slots_bulk():
    session = require_admin(modifying=True)
    data = _json_body()
    try:
        created = create_slots(current_app.config["DATABASE_PATH"], data, session["admin_id"], _zone())
    except ValueError as error:
        raise APIError(str(error), 400) from error
    except LookupError as error:
        raise APIError({"conflicts": error.args[0]}, 409) from error
    except sqlite3.OperationalError as error:
        raise _handle_database_error(error) from error
    return jsonify({"slots": created}), 201


@admin_api.patch("/slots/<int:slot_id>")
def patch_slot(slot_id: int):
    require_admin(modifying=True)
    try:
        slot_id = sqlite_identifier(slot_id, "идентификатор интервала")
        result = update_slot(current_app.config["DATABASE_PATH"], slot_id, _json_body(), _zone())
    except ValueError as error:
        raise APIError(str(error), 400) from error
    except LookupError as error:
        detail = error.args[0]
        if isinstance(detail, dict):
            raise APIError(detail, 409) from error
        raise APIError(str(detail), 409) from error
    except sqlite3.OperationalError as error:
        raise _handle_database_error(error) from error
    return jsonify(result)


@admin_api.delete("/slots/<int:slot_id>")
def remove_slot(slot_id: int):
    require_admin(modifying=True)
    try:
        slot_id = sqlite_identifier(slot_id, "идентификатор интервала")
        delete_slot(current_app.config["DATABASE_PATH"], slot_id)
    except ValueError as error:
        raise APIError(str(error), 400) from error
    except LookupError as error:
        raise APIError(str(error), 409) from error
    except sqlite3.OperationalError as error:
        raise _handle_database_error(error) from error
    return jsonify({"success": True})


@admin_api.get("/appointments")
def appointments():
    require_admin()
    try:
        page = int(request.args.get("page", "1"))
        per_page = int(request.args.get("per_page", "25"))
    except ValueError as error:
        raise APIError("Некорректный номер страницы", 400) from error
    if page < 1 or not 1 <= per_page <= 100:
        raise APIError("Некорректный размер страницы", 400)
    if page - 1 > SQLITE_INTEGER_MAX // per_page:
        raise APIError("Номер страницы слишком большой", 400)
    search = request.args.get("q", "").strip()
    if len(search) > 100:
        raise APIError("Слишком длинный поисковый запрос", 400)
    try:
        start = parse_date(request.args.get("from")) if request.args.get("from") else None
        end = parse_date(request.args.get("to")) if request.args.get("to") else None
        result = list_appointments(
            current_app.config["DATABASE_PATH"], _zone(),
            period=request.args.get("period", "upcoming"), search=search,
            page=page, per_page=per_page, start=start, end=end,
        )
    except ValueError as error:
        raise APIError(str(error), 400) from error
    except sqlite3.OperationalError as error:
        raise _handle_database_error(error) from error
    return jsonify(result)


@admin_api.get("/appointments/<int:appointment_id>")
def appointment(appointment_id: int):
    require_admin()
    try:
        appointment_id = sqlite_identifier(appointment_id, "идентификатор записи")
        result = appointment_detail(current_app.config["DATABASE_PATH"], appointment_id, _zone())
    except ValueError as error:
        raise APIError(str(error), 400) from error
    except sqlite3.OperationalError as error:
        raise _handle_database_error(error) from error
    if not result:
        raise APIError("Запись не найдена", 404)
    return jsonify(result)


@admin_api.post("/appointments/<int:appointment_id>/cancel")
def cancel(appointment_id: int):
    session = require_admin(modifying=True)
    try:
        appointment_id = sqlite_identifier(appointment_id, "идентификатор записи")
    except ValueError as error:
        raise APIError(str(error), 400) from error
    data = _json_body()
    reopen = data.get("reopen_slot")
    if not isinstance(reopen, bool):
        raise APIError("Укажите, нужно ли снова открыть время", 400)
    try:
        result = cancel_appointment(
            current_app.config["DATABASE_PATH"], appointment_id,
            session["admin_id"], reopen, _zone(),
        )
    except ValueError as error:
        raise APIError(str(error), 409) from error
    except LookupError as error:
        raise APIError(str(error), 409) from error
    except sqlite3.OperationalError as error:
        raise _handle_database_error(error) from error
    return jsonify(result)
