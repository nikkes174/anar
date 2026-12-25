from __future__ import annotations

from collections.abc import AsyncIterator

from fastapi import HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from miniapp.config import CoreSettings


def create_engine(settings: CoreSettings) -> AsyncEngine | None:
    if not settings.database_url:
        return None
    return create_async_engine(settings.database_url, pool_pre_ping=True, pool_recycle=1800, hide_parameters=True)


def create_session_factory(engine: AsyncEngine | None) -> async_sessionmaker[AsyncSession] | None:
    return async_sessionmaker(engine, expire_on_commit=False) if engine is not None else None


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    factory: async_sessionmaker[AsyncSession] | None = request.app.state.session_factory
    if factory is None:
        raise HTTPException(status_code=503, detail="Хранилище временно недоступно")
    async with factory() as session:
        yield session
