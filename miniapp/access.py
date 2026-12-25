"""Order-scoped access grants, independent of payment providers."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from miniapp.models import AccessGrant, Order, Program, ServiceVersion


async def unfinished_accompaniment_order(session: AsyncSession, client_id: int, service_id: int) -> Order | None:
    """Check under the service row lock held by both order creation paths."""
    return await session.scalar(select(Order).outerjoin(Program, Program.order_id == Order.id).where(
        Order.client_id == client_id, Order.service_id == service_id,
        Order.request_status.in_(("new", "review", "accepted")),
        func.coalesce(Program.status, Order.service_state).in_(("awaiting_start", "active", "paused")),
    ).order_by(Order.created_at.desc()).limit(1))


async def grant_order_access(session: AsyncSession, order: Order, grant_type: str) -> None:
    if order.client_id is None:
        raise ValueError("У заявки нет клиента")
    # The caller locks the order before granting access.
    grant = await session.scalar(select(AccessGrant).where(
        AccessGrant.order_id == order.id, AccessGrant.grant_type == grant_type,
    ))
    if grant is None:
        session.add(AccessGrant(id=uuid.uuid4(), order_id=order.id, client_id=order.client_id,
                               grant_type=grant_type, status="active"))
    elif grant.status != "active" or (grant.ends_at is not None and grant.ends_at <= datetime.now(timezone.utc)):
        grant.status = "active"
        grant.starts_at = datetime.now(timezone.utc)
        grant.ends_at = None
        grant.revoked_at = None


async def ensure_pending_program(session: AsyncSession, order: Order) -> Program:
    program = await session.scalar(select(Program).where(Program.order_id == order.id))
    if program is None:
        if order.client_id is None:
            raise ValueError("У заявки нет клиента")
        version = await session.scalar(select(ServiceVersion).where(
            ServiceVersion.service_id == order.service_id, ServiceVersion.version == order.service_version,
        ))
        program = Program(id=uuid.uuid4(), order_id=order.id, client_id=order.client_id,
                          status="awaiting_start", duration_days=version.duration_days if version and version.duration_days else 30)
        session.add(program)
    return program
