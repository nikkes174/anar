from __future__ import annotations

import hashlib
import hmac
import json
import uuid
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import and_, case, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from miniapp.config import CoreSettings
from miniapp.db import get_session
from miniapp.models import AvailabilitySlot, BookingReservation, Consultation, ConsultationHistory, RateLimit
from miniapp.jobs import enqueue_job


router = APIRouter(prefix="/api/legacy/booking", tags=["legacy-site-booking"])


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _zone(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError) as error:
        raise HTTPException(status_code=503, detail="Онлайн-запись временно недоступна") from error


def _configured(settings: CoreSettings) -> bool:
    return bool(settings.privacy_policy_url.startswith("https://") and settings.privacy_policy_version)


async def _rate_limit(request: Request, session: AsyncSession, scope: str, *, limit: int, window_seconds: int) -> None:
    settings: CoreSettings = request.app.state.settings
    address = (request.headers.get("x-forwarded-for", "").split(",", 1)[0].strip()
               or (request.client.host if request.client else "unknown"))
    subject = hmac.new(settings.secret_key.encode(), address.encode(), hashlib.sha256).hexdigest()
    now = _utcnow()
    statement = insert(RateLimit).values(scope=scope, subject_hash=subject, window_start=now, attempts=1)
    statement = statement.on_conflict_do_update(
        index_elements=[RateLimit.scope, RateLimit.subject_hash],
        set_={
            "attempts": case((RateLimit.window_start <= now - timedelta(seconds=window_seconds), 1), else_=RateLimit.attempts + 1),
            "window_start": case((RateLimit.window_start <= now - timedelta(seconds=window_seconds), now), else_=RateLimit.window_start),
        },
    ).returning(RateLimit.attempts)
    attempts = (await session.execute(statement)).scalar_one()
    await session.commit()
    if attempts > limit:
        raise HTTPException(status_code=429, detail="Слишком много запросов. Попробуйте позже")


async def _timezone(request: Request, session: AsyncSession) -> ZoneInfo:
    from miniapp.models import AppSetting

    setting = await session.get(AppSetting, "clinic.timezone")
    value = setting.setting_value.get("name") if setting else request.app.state.settings.clinic_timezone
    return _zone(str(value))


def _bounds(day: date, zone: ZoneInfo) -> tuple[datetime, datetime]:
    return (datetime.combine(day, time.min, tzinfo=zone).astimezone(timezone.utc),
            datetime.combine(day + timedelta(days=1), time.min, tzinfo=zone).astimezone(timezone.utc))


def _available(start: datetime, end: datetime, now: datetime):
    occupied = select(BookingReservation.id).where(BookingReservation.status.in_(("reserved", "booked")),
        BookingReservation.specialist_id == AvailabilitySlot.specialist_id,
        BookingReservation.starts_at < AvailabilitySlot.ends_at, BookingReservation.ends_at > AvailabilitySlot.starts_at).exists()
    return select(AvailabilitySlot).where(AvailabilitySlot.status == "free", AvailabilitySlot.starts_at >= start,
        AvailabilitySlot.starts_at < end, AvailabilitySlot.starts_at > now, ~occupied).order_by(AvailabilitySlot.starts_at)


def _slot_data(slot: AvailabilitySlot, zone: ZoneInfo) -> dict[str, object]:
    return {"id": slot.id, "starts_at": int(slot.starts_at.timestamp()), "ends_at": int(slot.ends_at.timestamp()),
            "start": slot.starts_at.astimezone(zone).strftime("%H:%M"), "end": slot.ends_at.astimezone(zone).strftime("%H:%M"),
            "duration_minutes": int((slot.ends_at - slot.starts_at).total_seconds() // 60)}


@router.get("/config")
async def booking_config(request: Request, session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    settings: CoreSettings = request.app.state.settings
    zone = await _timezone(request, session)
    enabled = _configured(settings)
    return {"timezone": zone.key, "booking_enabled": enabled, "privacy_policy_url": settings.privacy_policy_url if enabled else None,
            "privacy_policy_version": settings.privacy_policy_version if enabled else None,
            "message": None if enabled else "Онлайн-запись временно недоступна"}


@router.get("/availability")
async def booking_availability(request: Request, start_date: date = Query(alias="from"), end_date: date = Query(alias="to"),
                               session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    if end_date < start_date or (end_date - start_date).days > 61:
        raise HTTPException(status_code=400, detail="Диапазон запроса не может превышать 62 дня")
    await _rate_limit(request, session, "legacy-booking-availability", limit=120, window_seconds=60)
    zone = await _timezone(request, session)
    start, _ = _bounds(start_date, zone)
    _, end = _bounds(end_date, zone)
    slots = (await session.scalars(_available(start, end, _utcnow()))).all()
    counts: dict[str, int] = {}
    for slot in slots:
        key = slot.starts_at.astimezone(zone).date().isoformat()
        counts[key] = counts.get(key, 0) + 1
    return {"timezone": zone.key, "dates": [{"date": key, "available_count": counts[key]} for key in sorted(counts)]}


@router.get("/slots")
async def booking_slots(request: Request, day: date = Query(alias="date"), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    await _rate_limit(request, session, "legacy-booking-availability", limit=120, window_seconds=60)
    zone = await _timezone(request, session)
    start, end = _bounds(day, zone)
    slots = (await session.scalars(_available(start, end, _utcnow()))).all()
    return {"date": day.isoformat(), "timezone": zone.key, "slots": [_slot_data(slot, zone) for slot in slots]}


class SiteAppointmentPayload(BaseModel):
    slot_id: int = Field(gt=0)
    patient_name: str = Field(min_length=2, max_length=100)
    patient_phone: str = Field(min_length=7, max_length=30)
    consent: bool
    idempotency_key: uuid.UUID
    slot_starts_at: int = Field(ge=0, le=4_102_444_800)
    slot_ends_at: int = Field(ge=0, le=4_102_444_800)
    privacy_policy_version: str = Field(min_length=1, max_length=100)


@router.post("/appointments")
async def create_site_appointment(payload: SiteAppointmentPayload, request: Request, response: Response,
                                  session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    settings: CoreSettings = request.app.state.settings
    if not _configured(settings):
        raise HTTPException(status_code=503, detail="Онлайн-запись временно недоступна")
    await _rate_limit(request, session, "legacy-booking-appointments", limit=10, window_seconds=900)
    if not payload.consent or payload.privacy_policy_version != settings.privacy_policy_version:
        raise HTTPException(status_code=409, detail="Версия политики изменилась. Ознакомьтесь с документом и подтвердите согласие")
    name = " ".join(payload.patient_name.split())
    phone = "".join(char for char in payload.patient_phone if char in "+0123456789")
    if len(name) < 2 or len(phone) < 8 or len(phone) > 16 or not phone.lstrip("+").isdigit() or phone.count("+") > 1 or ("+" in phone and not phone.startswith("+")):
        raise HTTPException(status_code=400, detail="Проверьте имя и номер телефона")
    zone = await _timezone(request, session)
    slot_start = datetime.fromtimestamp(payload.slot_starts_at, timezone.utc)
    slot_end = datetime.fromtimestamp(payload.slot_ends_at, timezone.utc)
    fingerprint_payload = {"slot_id": payload.slot_id, "patient_name": name, "patient_phone": phone,
                           "slot_starts_at": payload.slot_starts_at, "slot_ends_at": payload.slot_ends_at,
                           "consent_version": payload.privacy_policy_version}
    canonical = json.dumps(fingerprint_payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    fingerprint = hmac.new(settings.secret_key.encode(), canonical, hashlib.sha256).hexdigest()
    key = str(payload.idempotency_key)
    existing = await session.scalar(select(Consultation).where(Consultation.source == "website", Consultation.legacy_id == key))
    if existing is not None:
        if not existing.booking_fingerprint or not hmac.compare_digest(existing.booking_fingerprint, fingerprint):
            raise HTTPException(status_code=409, detail="Ключ запроса уже использован с другими данными")
        reservation = await session.get(BookingReservation, existing.reservation_id) if existing.reservation_id else None
        if reservation is None:
            raise HTTPException(status_code=409, detail="Запись больше недоступна")
        response.status_code = 200
        return {"success": True, "booking_id": str(existing.id), "date": reservation.starts_at.astimezone(zone).date().isoformat(),
                "start": reservation.starts_at.astimezone(zone).strftime("%H:%M"), "end": reservation.ends_at.astimezone(zone).strftime("%H:%M"),
                "duration_minutes": int((reservation.ends_at - reservation.starts_at).total_seconds() // 60)}

    slot = await session.scalar(select(AvailabilitySlot).where(AvailabilitySlot.id == payload.slot_id).with_for_update())
    if slot is None or slot.status != "free" or slot.starts_at != slot_start or slot.ends_at != slot_end or slot.starts_at <= _utcnow():
        raise HTTPException(status_code=409, detail="Выбранное время больше недоступно")
    reservation = BookingReservation(id=uuid.uuid4(), slot_id=slot.id, specialist_id=slot.specialist_id, starts_at=slot.starts_at, ends_at=slot.ends_at,
        status="booked", source="website", legacy_id=key)
    session.add(reservation)
    await session.flush()
    consultation = Consultation(id=uuid.uuid4(), reservation_id=reservation.id, patient_name=name, contact_phone=phone,
        booking_fingerprint=fingerprint, privacy_policy_version=payload.privacy_policy_version, privacy_policy_accepted_at=_utcnow(),
        status="scheduled", source="website", legacy_id=key)
    session.add(consultation)
    session.add(ConsultationHistory(consultation_id=consultation.id, action="scheduled", new_reservation_id=reservation.id))
    await enqueue_job(session, job_type="website_new_booking", payload={"starts_at": reservation.starts_at.isoformat()}, run_at=_utcnow(),
                      idempotency_key=f"website-new-booking:{consultation.id}")
    try:
        await session.commit()
    except IntegrityError as error:
        await session.rollback()
        existing = await session.scalar(select(Consultation).where(Consultation.source == "website", Consultation.legacy_id == key))
        if existing and existing.booking_fingerprint and hmac.compare_digest(existing.booking_fingerprint, fingerprint):
            response.status_code = 200
            reservation = await session.get(BookingReservation, existing.reservation_id)
            if reservation:
                return {"success": True, "booking_id": str(existing.id), "date": reservation.starts_at.astimezone(zone).date().isoformat(),
                        "start": reservation.starts_at.astimezone(zone).strftime("%H:%M"), "end": reservation.ends_at.astimezone(zone).strftime("%H:%M"),
                        "duration_minutes": int((reservation.ends_at - reservation.starts_at).total_seconds() // 60)}
        raise HTTPException(status_code=409, detail="Это время уже занято. Обновите календарь") from error
    response.status_code = 201
    return {"success": True, "booking_id": str(consultation.id), "date": reservation.starts_at.astimezone(zone).date().isoformat(),
            "start": reservation.starts_at.astimezone(zone).strftime("%H:%M"), "end": reservation.ends_at.astimezone(zone).strftime("%H:%M"),
            "duration_minutes": int((reservation.ends_at - reservation.starts_at).total_seconds() // 60)}
