from flask import Flask, abort, redirect, request, send_from_directory
from werkzeug.exceptions import HTTPException, RequestEntityTooLarge

from backend.booking.routes import booking_api
from backend.errors import APIError, json_error
from backend.security import install_security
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
