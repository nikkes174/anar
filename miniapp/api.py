from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from sqlalchemy import text

from miniapp.config import CoreSettings
from miniapp.db import create_engine, create_session_factory
from miniapp.auth import admin_router, router as miniapp_auth_router
from miniapp.booking import router as miniapp_booking_router
from miniapp.payments import router as payment_router
from miniapp.cabinet import router as cabinet_router
from miniapp.admin import router as admin_console_router
from miniapp.legacy_booking import router as legacy_booking_router


def create_app(settings: CoreSettings | None = None) -> FastAPI:
    selected = settings or CoreSettings.load()
    selected.validate_for_runtime()
    engine = create_engine(selected)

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
    app.include_router(payment_router)
    app.include_router(cabinet_router)
    app.include_router(admin_console_router)
    app.include_router(legacy_booking_router)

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
