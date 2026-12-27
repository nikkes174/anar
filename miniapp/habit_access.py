"""Server-side entitlement for the habit tracker only."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from miniapp.accompaniment_access import paid_program_condition
from miniapp.clinic_time import clinic_tz
from miniapp.models import Consultation, Order, Program, Service


def habit_access_conditions(user_id, instant: datetime):
    today = instant.astimezone(clinic_tz()).date()
    accompaniment = exists(select(Program.id).where(
        Program.client_id == user_id, paid_program_condition(today, instant),
    ))
    consultation = exists(select(Consultation.id).join(Order, Order.id == Consultation.order_id)
        .join(Service, Service.id == Order.service_id).where(
            Consultation.client_id == user_id, Order.client_id == user_id,
            Consultation.status == "done", Order.payment_state == "paid",
            Service.service_type == "consultation",
        ))
    return accompaniment, consultation


async def habit_access_sources(session: AsyncSession, user_id: int, *, lock: bool = False) -> list[str]:
    if lock:
        # Payment and consultation changes lock the order; program changes lock the program.
        await session.execute(select(Program.id).where(Program.client_id == user_id)
                              .order_by(Program.id).with_for_update())
        await session.execute(select(Order.id).join(Consultation, Consultation.order_id == Order.id)
            .where(Order.client_id == user_id, Consultation.client_id == user_id)
            .order_by(Order.id).with_for_update(of=Order))
    result = (await session.execute(select(*habit_access_conditions(user_id, datetime.now(timezone.utc))))).one()
    return [source for source, allowed in zip(("accompaniment", "consultation"), result) if allowed]


async def require_habit_access(session: AsyncSession, user_id: int, *, lock: bool = False) -> None:
    if not await habit_access_sources(session, user_id, lock=lock):
        raise HTTPException(status_code=403, detail="Нет доступа к трекеру привычек")
