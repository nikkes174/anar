from __future__ import annotations

import hashlib
import hmac
import json
import uuid
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import and_, case, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from miniapp.auth import current_client
from miniapp.clinic_time import CLINIC_TIMEZONE, clinic_tz
from miniapp.booking_followup import complete_booking_followup
from miniapp.access import ensure_pending_program, grant_order_access, unfinished_accompaniment_order
from miniapp.db import get_session
from miniapp.jobs import enqueue_job
from miniapp.models import (
    RateLimit,
    AvailabilitySlot,
    BookingReservation,
    ConsentVersion,
    Consultation,
    Order,
    Program,
    Service,
    ServiceVersion,
    User,
)


router = APIRouter(prefix="/api/miniapp", tags=["miniapp-booking"])


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _zone(name: str) -> ZoneInfo:
    return clinic_tz()


def _local_bounds(day: date, zone: ZoneInfo) -> tuple[datetime, datetime]:
    start = datetime.combine(day, time.min, tzinfo=zone)
    end = datetime.combine(day + timedelta(days=1), time.min, tzinfo=zone)
    return start.astimezone(timezone.utc), end.astimezone(timezone.utc)


def _available_slots_query(start: datetime, end: datetime, now: datetime):
    occupied = select(BookingReservation.id).where(
        or_(
            BookingReservation.status == "booked",
            and_(BookingReservation.status == "reserved", BookingReservation.expires_at > now),
        ),
        BookingReservation.starts_at < AvailabilitySlot.ends_at,
        BookingReservation.ends_at > AvailabilitySlot.starts_at,
    ).exists()
    return select(AvailabilitySlot).where(
        AvailabilitySlot.status == "free",
        AvailabilitySlot.starts_at >= start,
        AvailabilitySlot.starts_at < end,
        AvailabilitySlot.starts_at > now,
        ~occupied,
    ).order_by(AvailabilitySlot.starts_at)


async def _service_duration(session: AsyncSession, service_id: int) -> int:
    duration = await session.execute(
        select(ServiceVersion.consultation_minutes)
        .join(Service, Service.id == ServiceVersion.service_id)
        .where(Service.id == service_id, Service.service_type == "consultation",
               Service.published.is_(True), Service.archived_at.is_(None), ServiceVersion.published.is_(True),
               ServiceVersion.version == Service.current_version))
    row = duration.one_or_none()
    if row is None:
        raise HTTPException(404, "Консультация недоступна")
    return row[0] or 60


def _slot_payload(slot: AvailabilitySlot, zone: ZoneInfo) -> dict[str, object]:
    return {
        "id": slot.id,
        "starts_at": slot.starts_at.isoformat(),
        "ends_at": slot.ends_at.isoformat(),
        "start": slot.starts_at.astimezone(zone).strftime("%H:%M"),
        "end": slot.ends_at.astimezone(zone).strftime("%H:%M"),
        "duration_minutes": int((slot.ends_at - slot.starts_at).total_seconds() // 60),
        "timezone": zone.key,
    }


@router.get("/services")
async def list_services(_user: User = Depends(current_client), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    rows = (await session.execute(
        select(Service, ServiceVersion)
        .join(ServiceVersion, and_(ServiceVersion.service_id == Service.id, ServiceVersion.version == Service.current_version))
        .where(Service.published.is_(True), Service.archived_at.is_(None), ServiceVersion.published.is_(True))
        .order_by(Service.sort_order.asc(), Service.id.asc())
    )).all()
    return {"services": [
        {
            "id": service.id,
            "slug": service.slug,
            "type": service.service_type,
            "title": version.title,
            "description": version.description,
            "price_cents": version.price_cents,
            "currency": version.currency,
            "terms_version": version.terms_version,
            "duration_days": version.duration_days,
            "consultation_minutes": version.consultation_minutes,
            "capacity": version.capacity,
            "manager_request_enabled": version.manager_request_enabled,
        }
        for service, version in rows
    ]}


@router.get("/documents")
async def list_documents(_user: User = Depends(current_client), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    rows = (await session.scalars(
        select(ConsentVersion).where(ConsentVersion.published.is_(True)).order_by(ConsentVersion.document_key, ConsentVersion.version)
    )).all()
    return {"documents": [{"id": row.id, "key": row.document_key, "version": row.version, "title": row.title, "url": row.url} for row in rows]}


@router.get("/availability")
async def availability(
    start_date: date = Query(alias="from"),
    end_date: date = Query(alias="to"),
    service_id: int | None = Query(default=None, gt=0),
    user: User = Depends(current_client),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    if end_date < start_date or (end_date - start_date).days > 62:
        raise HTTPException(status_code=400, detail="Диапазон дат должен быть от 1 до 63 дней")
    zone = _zone(user.timezone)
    start, _ = _local_bounds(start_date, zone)
    _, end = _local_bounds(end_date, zone)
    query = _available_slots_query(start, end, _utcnow())
    if service_id is not None:
        duration = await _service_duration(session, service_id)
        query = query.where(AvailabilitySlot.ends_at - AvailabilitySlot.starts_at == timedelta(minutes=duration))
    slots = (await session.scalars(query)).all()
    counts: dict[str, int] = {}
    for slot in slots:
        local_day = slot.starts_at.astimezone(zone).date().isoformat()
        counts[local_day] = counts.get(local_day, 0) + 1
    return {"timezone": zone.key, "dates": [{"date": key, "available_count": counts[key]} for key in sorted(counts)]}


@router.get("/slots")
async def list_slots(day: date = Query(alias="date"), service_id: int | None = Query(default=None, gt=0),
                     user: User = Depends(current_client), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    zone = _zone(user.timezone)
    start, end = _local_bounds(day, zone)
    query = _available_slots_query(start, end, _utcnow())
    if service_id is not None:
        duration = await _service_duration(session, service_id)
        query = query.where(AvailabilitySlot.ends_at - AvailabilitySlot.starts_at == timedelta(minutes=duration))
    rows = (await session.scalars(query)).all()
    return {"date": day.isoformat(), "timezone": zone.key, "slots": [_slot_payload(slot, zone) for slot in rows]}


class ConsentSelection(BaseModel):
    document_id: int = Field(gt=0)
    version: str = Field(min_length=1, max_length=100)


class CreateOrderPayload(BaseModel):
    service_id: int = Field(gt=0)
    slot_id: int | None = Field(default=None, gt=0)
    timezone: str = Field(default=CLINIC_TIMEZONE, min_length=1, max_length=100)
    age_confirmed: bool
    consents: list[ConsentSelection] = Field(default_factory=list, max_length=20)
    patient_name: str | None = Field(default=None, min_length=1, max_length=120)
    patient_age: int | None = Field(default=None, strict=True, ge=18, le=120)
    patient_weight_kg: Decimal | None = Field(default=None, gt=0, le=500, max_digits=5, decimal_places=2, allow_inf_nan=False)
    consultation_topic: str | None = Field(default=None, min_length=1, max_length=4000)

    @field_validator("patient_name", "consultation_topic", mode="before")
    @classmethod
    def trim_intake_text(cls, value: object) -> object:
        if isinstance(value, str):
            if "\x00" in value:
                raise ValueError("Недопустимый символ")
            return value.strip()
        return value

    @field_validator("patient_name")
    @classmethod
    def single_line_name(cls, value: str | None) -> str | None:
        if value and any(ord(char) < 32 or ord(char) == 127 for char in value):
            raise ValueError("Имя должно быть в одной строке")
        return value


def _order_fingerprint(payload: CreateOrderPayload) -> str:
    value = payload.model_dump(mode="json")
    # Preserve the original fingerprint for requests created before intake existed.
    for key in ("patient_name", "patient_age", "patient_weight_kg", "consultation_topic"):
        if value[key] is None:
            del value[key]
    if payload.patient_weight_kg is not None:
        value["patient_weight_kg"] = format(payload.patient_weight_kg, ".2f")
    value["consents"] = sorted(value["consents"], key=lambda item: (item["document_id"], item["version"]))
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def _order_payload(order: Order, reused: bool = False) -> dict[str, object]:
    return {
        "id": str(order.id),
        "service_id": order.service_id,
        "request_status": order.request_status,
        "service_status": order.service_state,
        "amount_cents": order.amount_cents,
        "price_set": order.price_set,
        "currency": order.currency,
        "created_at": order.created_at.isoformat() if order.created_at else None,
        "reused": reused,
    }


@router.post("/orders", status_code=201)
async def create_order(
    payload: CreateOrderPayload,
    request: Request,
    response: Response,
    user: User = Depends(current_client),
    session: AsyncSession = Depends(get_session),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> dict[str, object]:
    if not idempotency_key or len(idempotency_key) < 16 or len(idempotency_key) > 128:
        raise HTTPException(status_code=400, detail="Требуется ключ идемпотентности заказа")
    if not payload.age_confirmed:
        raise HTTPException(status_code=400, detail="Подтвердите, что вам исполнилось 18 лет")
    zone = _zone(payload.timezone)
    fingerprint = _order_fingerprint(payload)
    now = _utcnow()
    await session.commit()
    try:
        async with session.begin():
            await session.scalar(select(User.id).where(User.id == user.id).with_for_update())
            user.timezone = zone.key
            user.updated_at = now
            rate_key = hashlib.sha256(f"miniapp-order:{user.id}".encode()).hexdigest()
            rate_statement = insert(RateLimit).values(scope="miniapp-order", subject_hash=rate_key, window_start=now, attempts=1)
            rate_statement = rate_statement.on_conflict_do_update(
                index_elements=[RateLimit.scope, RateLimit.subject_hash],
                set_={"attempts": case((RateLimit.window_start <= now - timedelta(minutes=15), 1), else_=RateLimit.attempts + 1),
                      "window_start": case((RateLimit.window_start <= now - timedelta(minutes=15), now), else_=RateLimit.window_start)},
            ).returning(RateLimit.attempts)
            attempts = (await session.execute(rate_statement)).scalar_one()
            existing = await session.scalar(
                select(Order).where(Order.client_id == user.id, Order.idempotency_key == idempotency_key).with_for_update()
            )
            if existing is not None:
                if not hmac.compare_digest(existing.request_fingerprint, fingerprint):
                    raise HTTPException(status_code=409, detail="Ключ заказа уже использован с другими данными")
                response.status_code = 200
                return _order_payload(existing, reused=True)
            if attempts > 8:
                raise HTTPException(status_code=429, detail="Слишком много заказов. Попробуйте позже")

            selected_service = await session.execute(
                select(Service, ServiceVersion)
                .join(ServiceVersion, and_(ServiceVersion.service_id == Service.id, ServiceVersion.version == Service.current_version))
                .where(Service.id == payload.service_id, Service.published.is_(True), Service.archived_at.is_(None), ServiceVersion.published.is_(True))
                .with_for_update(of=Service)
            )
            pair = selected_service.one_or_none()
            if pair is None:
                raise HTTPException(status_code=404, detail="Услуга недоступна")
            service, version = pair
            if version.manager_request_enabled:
                raise HTTPException(status_code=409, detail="Для оформления этой услуги свяжитесь с менеджером")

            slot: AvailabilitySlot | None = None
            if service.service_type == "consultation":
                if any(value is None for value in (payload.patient_name, payload.patient_age,
                                                    payload.patient_weight_kg, payload.consultation_topic)):
                    raise HTTPException(status_code=422, detail="Заполните имя, возраст, вес и тему консультации")
                if payload.slot_id is None:
                    raise HTTPException(status_code=409, detail="Выберите свободное время для консультации")
                else:
                    slot = await session.scalar(
                        select(AvailabilitySlot).where(AvailabilitySlot.id == payload.slot_id).with_for_update()
                    )
                    if slot is None or slot.status != "free" or slot.starts_at <= now:
                        raise HTTPException(status_code=409, detail="Это время больше недоступно. Обновите календарь")
                    if slot.ends_at - slot.starts_at != timedelta(minutes=version.consultation_minutes or 60):
                        raise HTTPException(409, "Продолжительность интервала не соответствует услуге")
                    await session.execute(update(BookingReservation).where(
                        BookingReservation.specialist_id == slot.specialist_id,
                        BookingReservation.status == "reserved",
                        BookingReservation.expires_at <= now,
                        BookingReservation.starts_at < slot.ends_at,
                        BookingReservation.ends_at > slot.starts_at,
                    ).values(status="released", expires_at=None))
                    overlap = await session.scalar(
                        select(BookingReservation.id).where(
                            BookingReservation.specialist_id == slot.specialist_id,
                            or_(
                                BookingReservation.status == "booked",
                                and_(BookingReservation.status == "reserved", BookingReservation.expires_at > now),
                            ),
                            BookingReservation.starts_at < slot.ends_at,
                            BookingReservation.ends_at > slot.starts_at,
                        ).limit(1)
                    )
                    if overlap is not None:
                        raise HTTPException(status_code=409, detail="Это время уже зарезервировано. Обновите календарь")
            elif service.service_type == "accompaniment":
                if payload.slot_id is not None:
                    raise HTTPException(status_code=400, detail="Для сопровождения дата старта согласуется отдельно")
                existing_request = await unfinished_accompaniment_order(session, user.id, service.id)
                if existing_request is not None:
                    response.status_code = 200
                    return _order_payload(existing_request, reused=True)
                if version.capacity is not None:
                    current_programs = await session.scalar(
                        select(func.count(Program.id)).join(Order, Order.id == Program.order_id).where(
                            Order.service_id == service.id, Program.status.in_(("awaiting_start", "active", "paused")))
                    )
                    if int(current_programs or 0) >= version.capacity:
                        raise HTTPException(status_code=409, detail="Мест для сопровождения пока нет")
            else:
                raise HTTPException(status_code=500, detail="Услуга настроена некорректно")

            order = Order(
                id=uuid.uuid4(),
                client_id=user.id,
                service_id=service.id,
                service_version=version.version,
                source="telegram",
                request_status="new",
                payment_state="unpaid",
                service_state="scheduled" if slot is not None else ("awaiting_booking" if service.service_type == "consultation" else "awaiting_start"),
                amount_cents=version.price_cents or 0,
                price_set=version.price_cents is not None,
                currency=version.currency,
                terms_version=version.terms_version,
                source_attribution=user.first_source,
                idempotency_key=idempotency_key,
                request_fingerprint=fingerprint,
            )
            session.add(order)
            await session.flush()

            await grant_order_access(session, order, "cabinet")
            if slot is not None:
                await complete_booking_followup(session, user.id)
                reservation = BookingReservation(
                    id=uuid.uuid4(),
                    slot_id=slot.id,
                    order_id=order.id,
                    client_id=user.id,
                    specialist_id=slot.specialist_id,
                    starts_at=slot.starts_at,
                    ends_at=slot.ends_at,
                    status="booked",
                    source="telegram",
                )
                session.add(reservation)
                await session.flush()
                consultation = Consultation(id=uuid.uuid4(), order_id=order.id, reservation_id=reservation.id,
                    client_id=user.id, status="scheduled", source="telegram", patient_name=payload.patient_name,
                    patient_age=payload.patient_age, patient_weight_kg=payload.patient_weight_kg,
                    consultation_topic=payload.consultation_topic)
                session.add(consultation)
                await grant_order_access(session, order, "consultation")
                for hours in (24, 1):
                    run_at = slot.starts_at - timedelta(hours=hours)
                    if run_at > now:
                        await enqueue_job(session, job_type="consultation_reminder",
                            payload={"consultation_id": str(consultation.id), "hours_before": hours}, run_at=run_at,
                            idempotency_key=f"consultation-reminder:{consultation.id}:{reservation.id}:{hours}")
            elif service.service_type == "accompaniment":
                if any(value is not None for value in (payload.patient_name, payload.patient_age,
                                                       payload.patient_weight_kg, payload.consultation_topic)):
                    raise HTTPException(status_code=400, detail="Анкета предназначена для консультации")
                await ensure_pending_program(session, order)
            await enqueue_job(session, job_type="admin_service_request", payload={"order_id": str(order.id)},
                              run_at=now, idempotency_key=f"admin-service-request:{order.id}")
            await session.flush()
            result = _order_payload(order)
        return result
    except IntegrityError as error:
        await session.rollback()
        existing = await session.scalar(
            select(Order).where(Order.client_id == user.id, Order.idempotency_key == idempotency_key)
        )
        if existing is not None and hmac.compare_digest(existing.request_fingerprint, fingerprint):
            response.status_code = 200
            return _order_payload(existing, reused=True)
        raise HTTPException(status_code=409, detail="Заказ или время уже были оформлены. Обновите состояние") from error


@router.get("/orders/{order_id}")
async def get_order(order_id: uuid.UUID, user: User = Depends(current_client), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    order = await session.scalar(select(Order).where(Order.id == order_id, Order.client_id == user.id))
    if order is None:
        raise HTTPException(status_code=404, detail="Заказ не найден")
    return _order_payload(order)
