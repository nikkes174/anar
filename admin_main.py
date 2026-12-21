from __future__ import annotations

import sqlite3

from flask import Flask, redirect, request, send_from_directory
from werkzeug.exceptions import HTTPException, RequestEntityTooLarge

from backend.admin.auth import SESSION_COOKIE, find_admin_session
from backend.admin.routes import admin_api
from backend.errors import APIError, json_error
from backend.security import install_security
from config import PROJECT_ROOT, Settings


ADMIN_FRONTEND_ROOT = PROJECT_ROOT / "admin_frontend"


def create_admin_app(overrides: dict | None = None) -> Flask:
    settings = Settings.load(overrides)
    settings.validate_production()
    app = Flask(__name__, static_folder=None)
    app.config.update(settings.flask_config())
    install_security(app, "admin")
    app.register_blueprint(admin_api)

    @app.get("/")
    def admin_home():
        try:
            session = find_admin_session(app.config["DATABASE_PATH"], request.cookies.get(SESSION_COOKIE))
        except sqlite3.OperationalError:
            session = None
        if not session:
            return redirect("/login", code=302)
        return send_from_directory(ADMIN_FRONTEND_ROOT, "index.html")

    @app.get("/login")
    def admin_login_page():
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
