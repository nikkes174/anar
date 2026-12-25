"""The single entitlement rule for client-facing paid accompaniment features."""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone

from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from miniapp.config import CoreSettings
from miniapp.models import AccessGrant, Program, ProgramPeriod
from miniapp.programs import clinic_zone


def paid_program_condition(today: date, instant: datetime):
    """Shared SQL predicate for both entitlement and administrative paid counts."""
    period = aliased(ProgramPeriod)
    current_id = (select(period.id).where(period.program_id == Program.id,
        period.starts_on >= Program.starts_on, period.starts_on <= today, period.ends_on >= today,
    ).order_by(period.starts_on.desc(), period.created_at.desc()).limit(1).correlate(Program).scalar_subquery())
    return (
        (Program.status == "active") & (Program.starts_on <= today) & (Program.ends_on >= today) &
        exists(select(ProgramPeriod.id).where(ProgramPeriod.id == current_id,
            ProgramPeriod.payment_status == "paid", ProgramPeriod.payment_source == "manual",
            ProgramPeriod.payment_marked_by.is_not(None))) &
        exists(select(AccessGrant.id).where(AccessGrant.order_id == Program.order_id,
            AccessGrant.client_id == Program.client_id, AccessGrant.grant_type == "accompaniment",
            AccessGrant.status == "active", AccessGrant.starts_at <= instant,
            (AccessGrant.ends_at.is_(None)) | (AccessGrant.ends_at > instant)))
    )


async def paid_programs(session: AsyncSession, user_id: int, *, program_id: uuid.UUID | None = None,
                        order_id: uuid.UUID | None = None, clinic_timezone: str | None = None,
                        now: datetime | None = None, lock: bool = False) -> list[Program]:
    """Return only programs with an explicitly marked, current paid period."""
    if lock:
        locks = select(Program.id).where(Program.client_id == user_id)
        if program_id is not None:
            locks = locks.where(Program.id == program_id)
        if order_id is not None:
            locks = locks.where(Program.order_id == order_id)
        await session.execute(locks.order_by(Program.id).with_for_update())
    zone = await clinic_zone(session, clinic_timezone or CoreSettings.load().clinic_timezone)
    instant = now or datetime.now(timezone.utc)
    today = instant.astimezone(zone).date()
    query = select(Program).where(Program.client_id == user_id, paid_program_condition(today, instant))
    if program_id is not None:
        query = query.where(Program.id == program_id)
    if order_id is not None:
        query = query.where(Program.order_id == order_id)
    return list((await session.scalars(query.order_by(Program.created_at.desc()))).all())
