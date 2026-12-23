import httpx

from flask import Flask, Response, abort, redirect, request, send_from_directory
from werkzeug.exceptions import HTTPException, RequestEntityTooLarge

from backend.booking.routes import booking_api
from backend.errors import APIError, json_error
from backend.security import client_ip, install_security
from config import PROJECT_ROOT, Settings


FRONTEND_ROOT = PROJECT_ROOT / "fronted"
ASSETS_ROOT = FRONTEND_ROOT / "assets"


def create_public_app(overrides: dict | None = None) -> Flask:
    settings = Settings.load(overrides)
    settings.validate_production()
    app = Flask(__name__, static_folder=None)
    app.config.update(settings.flask_config())
    install_security(app, "public")
    app.register_blueprint(booking_api)

    @app.before_request
    def shared_backend_proxy():
        core_url = app.config.get("MINIAPP_CORE_API_URL")
        legacy_booking = request.path.startswith("/api/booking/")
        miniapp_api = request.path.startswith("/api/miniapp/") or request.path.startswith("/api/payments/")
        if not core_url or not (legacy_booking or miniapp_api):
            return None
        upstream_path = request.path.replace("/api/booking", "/api/legacy/booking", 1) if legacy_booking else request.path
        headers = {"Content-Type": request.headers.get("Content-Type", "application/json")}
        for header in ("Cookie", "X-CSRF-Token", "Idempotency-Key"):
            if request.headers.get(header):
                headers[header] = request.headers[header]
        headers["X-Forwarded-For"] = client_ip(app, request.remote_addr, request.headers.get("X-Forwarded-For"))
        try:
            upstream = httpx.request(
                request.method,
                f"{core_url}{upstream_path}",
                params=request.args,
                content=request.get_data(cache=False),
                headers=headers,
                timeout=httpx.Timeout(8.0, connect=2.0),
            )
        except httpx.HTTPError:
            return json_error("Расписание временно недоступно", 503)
        response_headers = {key: value for key, value in upstream.headers.items() if key.lower() in {"content-type", "cache-control", "retry-after"}}
        response = Response(upstream.content, status=upstream.status_code, headers=response_headers)
        for value in upstream.headers.get_list("set-cookie"):
            response.headers.add("Set-Cookie", value)
        if upstream.status_code >= 400 and legacy_booking:
            try:
                body = upstream.json()
                message = body.get("detail", "Запрос не может быть обработан") if isinstance(body, dict) else "Запрос не может быть обработан"
            except ValueError:
                message = "Запрос не может быть обработан"
            return json_error(message, upstream.status_code)
        return response

    @app.get("/")
    def home_page():
        return send_from_directory(FRONTEND_ROOT, "index.html")

    @app.get("/uslugi")
    @app.get("/uslugi/")
    def services_page():
        return send_from_directory(FRONTEND_ROOT, "uslugi/index.html")

    @app.get("/prajs")
    @app.get("/prajs/")
    def price_page():
        return send_from_directory(FRONTEND_ROOT, "prajs/index.html")

    @app.get("/obo-mne")
    @app.get("/obo-mne/")
    def about_page():
        return send_from_directory(FRONTEND_ROOT, "obo-mne/index.html")

    @app.get("/zapis")
    def booking_page_redirect():
        return redirect("/zapis/", code=308)

    @app.get("/zapis/")
    def booking_page():
        return send_from_directory(FRONTEND_ROOT, "zapis/index.html")

    @app.get("/styles.css")
    def stylesheet():
        return send_from_directory(FRONTEND_ROOT, "styles.css")

    @app.get("/site.js")
    def javascript():
        return send_from_directory(FRONTEND_ROOT, "site.js")

    @app.get("/assets/<path:filename>")
    def frontend_asset(filename: str):
        if not ASSETS_ROOT.is_dir():
            abort(404)
        return send_from_directory(ASSETS_ROOT, filename)

    miniapp_frontend_root = FRONTEND_ROOT / "miniapp"

    @app.get("/miniapp/")
    def miniapp_home():
        if not miniapp_frontend_root.is_dir():
            abort(404)
        return send_from_directory(miniapp_frontend_root, "index.html")

    @app.get("/miniapp/<path:filename>")
    def miniapp_asset(filename: str):
        if not miniapp_frontend_root.is_dir():
            abort(404)
        return send_from_directory(miniapp_frontend_root, filename)

    @app.errorhandler(APIError)
    def api_error(error: APIError):
        return json_error(error.message, error.status_code, code=error.code)

    @app.errorhandler(RequestEntityTooLarge)
    def request_too_large(_error):
        return json_error("Запрос слишком большой", 413) if request.path.startswith("/api/") else ("Запрос слишком большой", 413)

    @app.errorhandler(404)
    def not_found(_error):
        if request.path.startswith("/api/"):
            return json_error("Страница не найдена", 404)
        return send_from_directory(FRONTEND_ROOT, "404.html"), 404

    @app.errorhandler(500)
    def internal_error(_error):
        return json_error("Сервис временно недоступен", 500) if request.path.startswith("/api/") else ("Сервис временно недоступен", 500)

    @app.errorhandler(HTTPException)
    def http_error(error: HTTPException):
        if request.path.startswith("/api/"):
            return json_error("Запрос не может быть обработан", error.code or 400)
        return error

    return app


app = create_public_app()


if __name__ == "__main__":
    app.run(host=app.config["PUBLIC_HOST"], port=app.config["PUBLIC_PORT"], debug=False)
