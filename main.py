from pathlib import Path

from flask import Flask, abort, send_from_directory


PROJECT_ROOT = Path(__file__).resolve().parent
FRONTEND_ROOT = PROJECT_ROOT / "fronted"
ASSETS_ROOT = FRONTEND_ROOT / "assets"

app = Flask(__name__, static_folder=None)


def _page(filename: str):
    return send_from_directory(FRONTEND_ROOT, filename)


@app.get("/")
def home_page():
    return _page("index.html")


@app.get("/uslugi")
@app.get("/uslugi/")
def services_page():
    return _page("uslugi/index.html")


@app.get("/prajs")
@app.get("/prajs/")
def price_page():
    return _page("prajs/index.html")


@app.get("/obo-mne")
@app.get("/obo-mne/")
def about_page():
    return _page("obo-mne/index.html")


@app.get("/styles.css")
def stylesheet():
    return _page("styles.css")


@app.get("/site.js")
def javascript():
    return _page("site.js")


@app.get("/assets/<path:filename>")
def frontend_asset(filename: str):
    if not ASSETS_ROOT.is_dir():
        abort(404)
    return send_from_directory(ASSETS_ROOT, filename)


@app.errorhandler(404)
def not_found(_error):
    return _page("404.html"), 404


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
