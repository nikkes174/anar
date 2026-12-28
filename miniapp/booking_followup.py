"""Durable, consent-aware follow-up for an abandoned consultation booking."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from miniapp.auth import current_client
from miniapp.db import get_session
from miniapp.jobs import enqueue_job
from miniapp.models import BookingFollowup, BookingReservation, Consultation, Order, Service, ServiceVersion, User

router = APIRouter(prefix="/api/miniapp", tags=["booking-activity"])
INACTIVITY = timedelta(minutes=30)
COOLDOWN = timedelta(hours=24)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class BookingActivityPayload(BaseModel):
    state: Literal["started", "active"]
    service_id: int | None = Field(default=None, gt=0)


async def available_consultation(session: AsyncSession, service_id: int | None) -> bool:
    if service_id is None:
        return False
    return bool(await session.scalar(select(Service.id).join(ServiceVersion, and_(
        ServiceVersion.service_id == Service.id, ServiceVersion.version == Service.current_version)).where(
        Service.id == service_id, Service.service_type == "consultation", Service.published.is_(True),
        Service.archived_at.is_(None), ServiceVersion.published.is_(True),
        ServiceVersion.manager_request_enabled.is_(False))))


async def manager_request_enabled(session: AsyncSession, service_id: int | None) -> bool:
    if service_id is None:
        return False
    return bool(await session.scalar(select(Service.id).join(ServiceVersion, and_(
        ServiceVersion.service_id == Service.id, ServiceVersion.version == Service.current_version)).where(
        Service.id == service_id, ServiceVersion.manager_request_enabled.is_(True))))


async def _enqueue(session: AsyncSession, followup: BookingFollowup, run_at: datetime) -> None:
    await enqueue_job(session, job_type="consultation_abandonment",
        payload={"user_id": followup.user_id, "generation": str(followup.generation)}, run_at=run_at,
        idempotency_key=f"consultation-abandonment:{followup.generation}:{run_at.isoformat()}")


@router.post("/booking-activity")
async def record_booking_activity(payload: BookingActivityPayload, request: Request, user: User = Depends(current_client),
                                  session: AsyncSession = Depends(get_session)) -> dict[str, bool]:
    if user.telegram_user_id in request.app.state.settings.admin_telegram_ids:
        return {"scheduled": False}
    # The same user lock is taken when an order is created and when a worker claims a follow-up.
    await session.scalar(select(User.id).where(User.id == user.id).with_for_update())
    followup = await session.get(BookingFollowup, user.id)
    now = _utcnow()
    if not user.notifications_enabled or not user.telegram_user_id:
        return {"scheduled": False}
    if payload.service_id is not None and not await available_consultation(session, payload.service_id):
        return {"scheduled": False}
    if followup and followup.status == "pending":
        followup.last_activity_at = now
        if payload.service_id is not None:
            followup.service_id = payload.service_id
    elif payload.state == "started" and (not followup or not followup.last_attempt_at or now - followup.last_attempt_at >= COOLDOWN):
        if followup is None:
            followup = BookingFollowup(user_id=user.id)
            session.add(followup)
        followup.generation = uuid.uuid4()
        followup.service_id = payload.service_id
        followup.started_at = followup.last_activity_at = now
        followup.status = "pending"
        await _enqueue(session, followup, now + INACTIVITY)
    await session.commit()
    return {"scheduled": bool(followup and followup.status == "pending")}


async def complete_booking_followup(session: AsyncSession, user_id: int) -> None:
    # Caller holds the user lock and commits this together with the consultation.
    followup = await session.get(BookingFollowup, user_id)
    if followup and followup.status == "pending":
        followup.status = "completed"


async def prepare_booking_followup(session: AsyncSession, job: dict, now: datetime, admin_ids: tuple[int, ...]) -> bool:
    user_id = job["payload"].get("user_id")
    if not isinstance(user_id, int):
        return False
    user = await session.scalar(select(User).where(User.id == user_id).with_for_update())
    followup = await session.get(BookingFollowup, user_id) if user else None
    if not followup or str(followup.generation) != job["payload"].get("generation"):
        return False
    # A retry of this same delivery is safe; NotificationDelivery handles uncertain outcomes.
    retry = followup.status == "sent" and followup.last_job_id == job["id"]
    if followup.status != "pending" and not retry:
        return False
    # A service can switch to personal-chat requests after a follow-up was queued.
    if await manager_request_enabled(session, followup.service_id):
        followup.status = "completed"
        return False
    if not user.notifications_enabled or not user.telegram_user_id or user.telegram_user_id in admin_ids:
        followup.status = "completed"
        return False
    booked = await session.scalar(select(Order.id).join(Service, Service.id == Order.service_id).where(
        Order.client_id == user_id, Service.service_type == "consultation",
        Order.request_status.not_in(("canceled", "rejected")),
        or_(Order.created_at >= followup.started_at, Order.id.in_(select(Consultation.order_id)
            .join(BookingReservation, BookingReservation.id == Consultation.reservation_id).where(
                Consultation.client_id == user_id, Consultation.status.in_(("scheduled", "moved")),
                BookingReservation.status == "booked", BookingReservation.ends_at > now))),
    ).limit(1))
    if booked:
        followup.status = "completed"
        return False
    if retry:
        return True
    due = followup.last_activity_at + INACTIVITY
    if now < due:
        await _enqueue(session, followup, due)
        return False
    if followup.last_attempt_at and now - followup.last_attempt_at < COOLDOWN:
        followup.status = "completed"
        return False
    followup.status, followup.last_attempt_at, followup.last_job_id = "sent", now, job["id"]
    return True
