from __future__ import annotations

import sqlite3
import httpx

from flask import Flask, Response, redirect, request, send_from_directory
from werkzeug.exceptions import HTTPException, RequestEntityTooLarge

from backend.admin.auth import SESSION_COOKIE, find_admin_session
from backend.admin.routes import admin_api
from backend.errors import APIError, json_error
from backend.security import client_ip, install_security
from config import PROJECT_ROOT, Settings


ADMIN_FRONTEND_ROOT = PROJECT_ROOT / "admin_frontend"


def create_admin_app(overrides: dict | None = None) -> Flask:
    settings = Settings.load(overrides)
    settings.validate_production()
    app = Flask(__name__, static_folder=None)
    app.config.update(settings.flask_config())
    install_security(app, "admin")
    app.register_blueprint(admin_api)

    @app.before_request
    def shared_admin_api_proxy():
        core_url = app.config.get("MINIAPP_CORE_API_URL")
        if not core_url or not request.path.startswith("/api/admin/"):
            return None
        headers = {"Content-Type": request.headers.get("Content-Type", "application/json")}
        for header in ("Cookie", "X-CSRF-Token"):
            if request.headers.get(header):
                headers[header] = request.headers[header]
        headers["X-Forwarded-For"] = client_ip(app, request.remote_addr, request.headers.get("X-Forwarded-For"))
        try:
            upstream = httpx.request(request.method, f"{core_url}{request.path}", params=request.args,
                                     content=request.get_data(cache=False), headers=headers,
                                     timeout=httpx.Timeout(8.0, connect=2.0))
        except httpx.HTTPError:
            return json_error("Административный сервис временно недоступен", 503)
        response = Response(upstream.content, status=upstream.status_code,
                            headers={key: value for key, value in upstream.headers.items() if key.lower() in {"content-type", "cache-control", "retry-after", "content-disposition"}})
        for value in upstream.headers.get_list("set-cookie"):
            response.headers.add("Set-Cookie", value)
        if upstream.status_code >= 400:
            try:
                body = upstream.json()
                detail = body.get("detail", "Запрос не может быть обработан") if isinstance(body, dict) else "Запрос не может быть обработан"
            except ValueError:
                detail = "Запрос не может быть обработан"
            return json_error(detail, upstream.status_code)
        return response

    def has_core_admin_session() -> bool:
        core_url = app.config.get("MINIAPP_CORE_API_URL")
        if not core_url:
            return False
        try:
            result = httpx.get(f"{core_url}/api/admin/auth/me", headers={"Cookie": request.headers.get("Cookie", "")}, timeout=httpx.Timeout(3.0, connect=1.0))
        except httpx.HTTPError:
            return False
        return result.status_code == 200

    @app.get("/")
    def admin_home():
        if app.config.get("MINIAPP_CORE_API_URL"):
            if not has_core_admin_session():
                return redirect("/login", code=302)
            return send_from_directory(ADMIN_FRONTEND_ROOT, "index.html")
        try:
            session = find_admin_session(app.config["DATABASE_PATH"], request.cookies.get(SESSION_COOKIE))
        except sqlite3.OperationalError:
            session = None
        if not session:
            return redirect("/login", code=302)
        return send_from_directory(ADMIN_FRONTEND_ROOT, "index.html")

    @app.get("/login")
    def admin_login_page():
        if app.config.get("MINIAPP_CORE_API_URL"):
            if has_core_admin_session():
                return redirect("/", code=302)
            return send_from_directory(ADMIN_FRONTEND_ROOT, "login.html")
        try:
            session = find_admin_session(app.config["DATABASE_PATH"], request.cookies.get(SESSION_COOKIE))
        except sqlite3.OperationalError:
            session = None
        if session:
            return redirect("/", code=302)
        return send_from_directory(ADMIN_FRONTEND_ROOT, "login.html")

    @app.get("/assets/<path:filename>")
    def admin_asset(filename: str):
        return send_from_directory(ADMIN_FRONTEND_ROOT / "assets", filename)

    @app.errorhandler(APIError)
    def api_error(error: APIError):
        return json_error(error.message, error.status_code, code=error.code)

    @app.errorhandler(RequestEntityTooLarge)
    def request_too_large(_error):
        return json_error("Запрос слишком большой", 413)

    @app.errorhandler(404)
    def not_found(_error):
        return json_error("Страница не найдена", 404) if request.path.startswith("/api/") else ("Страница не найдена", 404)

    @app.errorhandler(500)
    def internal_error(_error):
        return json_error("Сервис временно недоступен", 500)

    @app.errorhandler(HTTPException)
    def http_error(error: HTTPException):
        if request.path.startswith("/api/"):
            return json_error("Запрос не может быть обработан", error.code or 400)
        return error

    return app


app = create_admin_app()


if __name__ == "__main__":
    app.run(host=app.config["ADMIN_HOST"], port=app.config["ADMIN_PORT"], debug=False)
