from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from miniapp.config import CoreSettings
from miniapp.db import create_engine, create_session_factory
from miniapp.auth import admin_router, router as miniapp_auth_router
from miniapp.booking import router as miniapp_booking_router
from miniapp.booking_followup import router as booking_followup_router
from miniapp.cabinet import router as cabinet_router
from miniapp.admin import router as admin_console_router
from miniapp.habits_api import admin_router as admin_habits_router, client_router as habits_router
from miniapp.assets import AssetBundle

PROJECT_ROOT = Path(__file__).resolve().parents[1]
MINIAPP_FRONTEND = PROJECT_ROOT / "fronted" / "miniapp"
ADMIN_FRONTEND = PROJECT_ROOT / "admin_frontend"


def create_app(settings: CoreSettings | None = None) -> FastAPI:
    selected = settings or CoreSettings.load()
    selected.validate_for_runtime()
    engine = create_engine(selected)
    shell = (MINIAPP_FRONTEND / "telegram-shell.js").read_bytes()
    shell_style = (MINIAPP_FRONTEND / "telegram-shell.css").read_bytes()
    mini_assets = AssetBundle(MINIAPP_FRONTEND, MINIAPP_FRONTEND, "/miniapp/assets")
    loader_script = (MINIAPP_FRONTEND / "dna-loader.js").read_bytes()
    loader_style = (MINIAPP_FRONTEND / "dna-loader.css").read_bytes()
    admin_assets = AssetBundle(ADMIN_FRONTEND, ADMIN_FRONTEND / "assets", "/admin/assets", {
        "telegram-shell.js": shell, "telegram-shell.css": shell_style, "dna-loader.js": loader_script, "dna-loader.css": loader_style,
        "habit-components.js": (MINIAPP_FRONTEND / "habit-components.js").read_bytes(),
        "habit-components.css": (MINIAPP_FRONTEND / "habit-components.css").read_bytes(),
        **{name: (MINIAPP_FRONTEND / name).read_bytes() for name in (
            "telegram-web-app.js", "telegram-compat.js", "startup-guard.js", "startup-guard.css", "local-fonts.css"
        )},
        **{path.name: path.read_bytes() for path in MINIAPP_FRONTEND.glob("*.woff2")},
    })

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        yield
        if app.state.engine is not None:
            await app.state.engine.dispose()

    app = FastAPI(title="Anar Mini App API", version="2.0.0", lifespan=lifespan)
    app.state.settings = selected
    app.state.engine = engine
    app.state.session_factory = create_session_factory(engine)
    app.include_router(miniapp_auth_router)
    app.include_router(admin_router)
    app.include_router(miniapp_booking_router)
    app.include_router(booking_followup_router)
    app.include_router(cabinet_router)
    app.include_router(admin_console_router)
    app.include_router(habits_router)
    app.include_router(admin_habits_router)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, error: RequestValidationError):
        if request.url.path == "/api/miniapp/orders":
            # Pydantic errors otherwise include the submitted sensitive input.
            details = [{key: item[key] for key in ("loc", "msg", "type") if key in item}
                       for item in error.errors()]
            return JSONResponse(status_code=422, content={"detail": details}, headers={"Cache-Control": "no-store"})
        return await request_validation_exception_handler(request, error)

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; "
            "style-src 'self' 'unsafe-inline'; font-src 'self'; img-src 'self' data: blob:; "
            "connect-src 'self'; object-src 'none'; base-uri 'self'; "
            "frame-ancestors 'self' https://web.telegram.org"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        if request.url.path.startswith("/api/admin/") or request.url.path == "/api/miniapp/orders":
            response.headers["Cache-Control"] = "no-store"
        elif "cache-control" not in response.headers and "/assets/" in request.url.path:
            response.headers["Cache-Control"] = "no-cache"
        return response

    @app.get("/", include_in_schema=False)
    async def app_entry() -> RedirectResponse:
        return RedirectResponse("/miniapp/", status_code=307)

    @app.get("/miniapp", include_in_schema=False)
    async def miniapp_entry_redirect() -> RedirectResponse:
        return RedirectResponse("/miniapp/", status_code=307)

    @app.get("/miniapp/", include_in_schema=False)
    async def miniapp_entry():
        return mini_assets.page()

    @app.get("/miniapp/assets/{version}/{filename}", include_in_schema=False)
    async def miniapp_versioned_asset(version: str, filename: str):
        return mini_assets.asset(version, filename)

    app.mount("/miniapp/assets", StaticFiles(directory=MINIAPP_FRONTEND), name="miniapp-assets")

    @app.get("/admin", include_in_schema=False)
    async def admin_entry_redirect() -> RedirectResponse:
        return RedirectResponse("/admin/", status_code=307)

    @app.get("/admin/", include_in_schema=False)
    async def admin_entry():
        return admin_assets.page()

    @app.get("/admin/login", include_in_schema=False)
    async def admin_login_page() -> RedirectResponse:
        return RedirectResponse("/miniapp/", status_code=307)

    @app.get("/admin/assets/{version}/{filename}", include_in_schema=False)
    async def admin_versioned_asset(version: str, filename: str):
        return admin_assets.asset(version, filename)

    app.mount("/admin/assets", StaticFiles(directory=ADMIN_FRONTEND / "assets"), name="admin-assets")

    @app.get("/health/live", tags=["health"])
    async def health_live() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/health/ready", tags=["health"])
    async def health_ready() -> dict[str, str]:
        if app.state.engine is None:
            raise HTTPException(status_code=503, detail="PostgreSQL не настроен")
        try:
            async with app.state.engine.connect() as connection:
                await connection.execute(text("SELECT 1"))
        except Exception as error:
            raise HTTPException(status_code=503, detail="Хранилище временно недоступно") from error
        return {"status": "ready", "database": "postgresql"}

    return app


app = create_app()
