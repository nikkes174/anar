from __future__ import annotations

import uuid
import hashlib
from pathlib import Path
from datetime import date, datetime, time, timedelta, timezone
from datetime import date as Date
from decimal import Decimal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import and_, func, or_, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from miniapp.auth import current_admin, require_admin_csrf
from miniapp.db import get_session
from miniapp.models import (
    AccessGrant,
    AppSetting,
    AdminUser,
    AuditLog,
    BackgroundJob,
    AvailabilitySlot,
    BookingReservation,
    CheckIn,
    Consultation,
    ConsultationChangeRequest,
    ConsultationHistory,
    ConsentVersion,
    NotificationDelivery,
    Order,
    PaymentAttempt,
    PaymentEvent,
    PauseInterval,
    Program,
    Refund,
    RefundEvent,
    Resource,
    ResourceAssignment,
    Service,
    ServiceVersion,
    TaskEvent,
    TaskInstance,
    TaskTemplate,
    User,
)
from miniapp.payments import YooKassaClient, YooKassaError, _amount_cents, _format_amount
from miniapp.jobs import enqueue_job
from miniapp.schedule import generate_slot_candidates


router = APIRouter(prefix="/api/admin", tags=["admin-console"])


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _owner(admin: AdminUser) -> AdminUser:
    if admin.role != "owner":
        raise HTTPException(status_code=403, detail="Недостаточно прав")
    return admin


def _zone(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError) as error:
        raise HTTPException(status_code=400, detail="Некорректный часовой пояс") from error


async def _clinic_zone(session: AsyncSession, request: Request) -> ZoneInfo:
    setting = await session.get(AppSetting, "clinic.timezone")
    return _zone(str(setting.setting_value.get("name")) if setting else request.app.state.settings.clinic_timezone)


def _audit(session: AsyncSession, admin: AdminUser, action: str, object_type: str, object_id: str, detail: dict | None = None) -> None:
    session.add(AuditLog(admin_id=admin.id, action=action, object_type=object_type, object_id=object_id, before_after=detail or {}))


def _order_data(order: Order) -> dict[str, object]:
    return {"id": str(order.id), "client_id": order.client_id, "service_id": order.service_id, "service_version": order.service_version,
            "request_status": order.request_status, "payment_status": order.payment_state, "service_status": order.service_state,
            "amount_cents": order.amount_cents, "currency": order.currency, "source": order.source,
            "created_at": order.created_at.isoformat() if order.created_at else None}


async def _cancel_program_reminders(session: AsyncSession, program_id: uuid.UUID) -> None:
    await session.execute(update(BackgroundJob).where(
        BackgroundJob.status.in_(("pending", "retry")),
        BackgroundJob.payload["program_id"].astext == str(program_id),
    ).values(status="canceled", updated_at=_utcnow()))
    task_ids = (await session.scalars(select(TaskInstance.id).where(
        TaskInstance.program_id == program_id, TaskInstance.status == "pending",
    ))).all()
    if task_ids:
        await session.execute(update(BackgroundJob).where(
            BackgroundJob.status.in_(("pending", "retry")),
            BackgroundJob.job_type == "task_reminder",
            BackgroundJob.payload["task_id"].astext.in_([str(task_id) for task_id in task_ids]),
        ).values(status="canceled", updated_at=_utcnow()))


async def _enqueue_task_reminder(session: AsyncSession, task: TaskInstance, *, suffix: str) -> None:
    reminder_at = task.due_at - timedelta(days=1)
    if task.status == "pending" and reminder_at > _utcnow():
        await enqueue_job(session, job_type="task_reminder", payload={"task_id": str(task.id)}, run_at=reminder_at,
                          idempotency_key=f"task-reminder:{task.id}:{suffix}")


class SlotPayload(BaseModel):
    starts_at: datetime
    ends_at: datetime
    specialist_id: int = Field(default=1, gt=0)
    status: str = Field(default="free", pattern="^(free|closed)$")


class SlotStatusPayload(BaseModel):
    status: str | None = Field(default=None, pattern="^(free|closed)$")
    is_available: bool | None = None
    date: Date | None = None
    start: str | None = Field(default=None, pattern="^([01][0-9]|2[0-3]):[0-5][0-9]$")
    end: str | None = Field(default=None, pattern="^([01][0-9]|2[0-3]):[0-5][0-9]$")


class OrderStatusPayload(BaseModel):
    status: str = Field(pattern="^(new|review|accepted|rejected|canceled)$")


class ManualOrderPayload(BaseModel):
    client_id: int = Field(gt=0)
    service_id: int = Field(gt=0)


class ServicePayload(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    description: str = Field(max_length=10000)
    price_cents: int = Field(ge=0, le=100_000_000)
    terms_version: str = Field(min_length=1, max_length=100)
    duration_days: int | None = Field(default=None, ge=1, le=365)
    consultation_minutes: int | None = Field(default=None, ge=15, le=240)
    capacity: int | None = Field(default=None, ge=1, le=5000)
    published: bool


class StartProgramPayload(BaseModel):
    starts_on: date


class ProgramReviewPayload(BaseModel):
    next_review_at: datetime | None = None


class ChangeRequestStatusPayload(BaseModel):
    status: str = Field(pattern="^rejected$")


class TaskPayload(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=3000)
    due_at: datetime


class TaskAdminUpdatePayload(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=3000)
    due_at: datetime | None = None
    status: str | None = Field(default=None, pattern="^(pending|done|not_done|skipped|canceled)$")


class TaskTemplatePayload(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=3000)
    due_offset_days: int = Field(ge=0, le=365)
    recurrence_days: int | None = Field(default=None, ge=1, le=365)
    active: bool = True


class ResourcePayload(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    resource_type: str = Field(pattern="^(text|link|pdf)$")
    content: str = Field(default="", max_length=30000)
    private_storage_key: str | None = Field(default=None, max_length=500)
    published: bool = False


class RefundPayload(BaseModel):
    amount_cents: int = Field(gt=0, le=100_000_000)


class DocumentPayload(BaseModel):
    document_key: str = Field(min_length=1, max_length=100, pattern="^[a-z0-9_-]+$")
    version: str = Field(min_length=1, max_length=100)
    title: str = Field(min_length=1, max_length=200)
    url: str = Field(min_length=1, max_length=2000)
    published: bool = False


class SettingsPayload(BaseModel):
    booking_allow_without_slot: bool | None = None
    clinic_timezone: str | None = Field(default=None, min_length=1, max_length=100)
    reservation_ttl_seconds: int | None = Field(default=None, ge=60, le=3600)
    clinic_contacts: dict[str, str] | None = None
    notification_templates: dict[str, str] | None = None


class ScheduleOrderPayload(BaseModel):
    slot_id: int = Field(gt=0)
    meeting_instructions: str = Field(default="", max_length=3000)


class ConsultationStatusPayload(BaseModel):
    status: str = Field(pattern="^(done|no_show|canceled)$")


class MoveConsultationPayload(BaseModel):
    slot_id: int = Field(gt=0)
    meeting_instructions: str | None = Field(default=None, max_length=3000)


@router.get("/dashboard")
async def dashboard(request: Request, admin: AdminUser = Depends(current_admin), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    now = _utcnow()
    timezone_setting = await session.get(AppSetting, "clinic.timezone")
    zone = _zone(str(timezone_setting.setting_value.get("name")) if timezone_setting else request.app.state.settings.clinic_timezone)
    today = now.astimezone(zone).date()
    today_start = datetime.combine(today, time.min, tzinfo=zone).astimezone(timezone.utc)
    today_end = datetime.combine(today + timedelta(days=1), time.min, tzinfo=zone).astimezone(timezone.utc)
    appointments_today = await session.scalar(select(func.count(Consultation.id)).join(BookingReservation, BookingReservation.id == Consultation.reservation_id).where(Consultation.status == "scheduled", BookingReservation.starts_at >= today_start, BookingReservation.starts_at < today_end))
    active_programs = await session.scalar(select(func.count(Program.id)).where(Program.status.in_(("active", "paused"))))
    orders_new = await session.scalar(select(func.count(Order.id)).where(Order.request_status == "new"))
    paid_orders = await session.scalar(select(func.count(Order.id)).where(Order.payment_state.in_(("paid", "partial_refund"))))
    due_tasks = await session.scalar(select(func.count(TaskInstance.id)).where(TaskInstance.due_at <= now, TaskInstance.status == "pending"))
    ending_soon = await session.scalar(select(func.count(Program.id)).where(Program.status == "active", Program.ends_on >= today, Program.ends_on <= today + timedelta(days=7)))
    notification_errors = await session.scalar(select(func.count(NotificationDelivery.id)).where(NotificationDelivery.status.in_(("failed", "unknown"))))
    upcoming_rows = (await session.execute(select(Consultation, BookingReservation).join(BookingReservation, BookingReservation.id == Consultation.reservation_id)
        .where(Consultation.status == "scheduled", BookingReservation.status == "booked", BookingReservation.starts_at >= now)
        .order_by(BookingReservation.starts_at).limit(10))).all()
    upcoming = []
    for consultation, reservation in upcoming_rows:
        upcoming.append({"id": str(consultation.id), "booking_id": str(consultation.id), "patient_name": consultation.patient_name or "Клиент Mini App",
            "patient_phone": consultation.contact_phone or "", "status": "booked", "date": reservation.starts_at.astimezone(zone).date().isoformat(),
            "start": reservation.starts_at.astimezone(zone).strftime("%H:%M"), "end": reservation.ends_at.astimezone(zone).strftime("%H:%M"),
            "duration_minutes": int((reservation.ends_at - reservation.starts_at).total_seconds() // 60)})
    free_today = await session.scalar(select(func.count(AvailabilitySlot.id)).where(AvailabilitySlot.status == "free",
        AvailabilitySlot.starts_at >= today_start, AvailabilitySlot.starts_at < today_end, AvailabilitySlot.starts_at > now,
        ~select(BookingReservation.id).where(BookingReservation.status.in_(("reserved", "booked")), BookingReservation.starts_at < AvailabilitySlot.ends_at, BookingReservation.ends_at > AvailabilitySlot.starts_at).exists()))
    return {"new_requests": int(orders_new or 0), "paid_orders": int(paid_orders or 0), "appointments_today": int(appointments_today or 0),
            "active_programs": int(active_programs or 0), "overdue_tasks": int(due_tasks or 0), "programs_ending_7_days": int(ending_soon or 0),
            "notification_errors": int(notification_errors or 0),
            "today_appointments": int(appointments_today or 0), "upcoming_appointments": int(await session.scalar(select(func.count(Consultation.id)).join(BookingReservation, BookingReservation.id == Consultation.reservation_id).where(Consultation.status == "scheduled", BookingReservation.starts_at >= now)) or 0),
            "free_slots_today": int(free_today or 0), "upcoming": upcoming}


@router.get("/clients")
async def clients(q: str = Query(default="", max_length=100), limit: int = Query(default=50, ge=1, le=100), offset: int = Query(default=0, ge=0), admin: AdminUser = Depends(current_admin), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    query = select(User)
    if q.strip():
        term = f"%{q.strip()}%"
        query = query.where(or_(User.first_name.ilike(term), User.last_name.ilike(term), User.username.ilike(term), User.telegram_user_id.cast(str).ilike(term)))
    rows = (await session.scalars(query.order_by(User.created_at.desc()).offset(offset).limit(limit))).all()
    return {"clients": [{"id": row.id, "telegram_user_id": row.telegram_user_id, "username": row.username,
                         "first_name": row.first_name, "last_name": row.last_name, "created_at": row.created_at.isoformat()} for row in rows]}


@router.get("/clients/{client_id}")
async def client_detail(client_id: int, admin: AdminUser = Depends(current_admin), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    user = await session.get(User, client_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Клиент не найден")
    orders = (await session.scalars(select(Order).where(Order.client_id == client_id).order_by(Order.created_at.desc()).limit(100))).all()
    grants = (await session.scalars(select(AccessGrant).where(AccessGrant.client_id == client_id).order_by(AccessGrant.created_at.desc()))).all()
    programs = (await session.scalars(select(Program).where(Program.client_id == client_id).order_by(Program.created_at.desc()))).all()
    consultations = (await session.execute(select(Consultation, BookingReservation).join(
        BookingReservation, BookingReservation.id == Consultation.reservation_id,
    ).where(Consultation.client_id == client_id).order_by(BookingReservation.starts_at.desc()).limit(100))).all()
    order_ids = [order.id for order in orders]
    payments = (await session.scalars(select(PaymentAttempt).where(PaymentAttempt.order_id.in_(order_ids)).order_by(PaymentAttempt.created_at.desc()))).all() if order_ids else []
    refunds = (await session.scalars(select(Refund).where(Refund.order_id.in_(order_ids)).order_by(Refund.created_at.desc()))).all() if order_ids else []
    program_ids = [program.id for program in programs]
    tasks = (await session.scalars(select(TaskInstance).where(TaskInstance.program_id.in_(program_ids)).order_by(TaskInstance.due_at))).all() if program_ids else []
    return {"client": {"id": user.id, "telegram_user_id": user.telegram_user_id, "username": user.username, "first_name": user.first_name,
                        "last_name": user.last_name, "timezone": user.timezone, "notifications_enabled": user.notifications_enabled},
            "orders": [_order_data(order) for order in orders],
            "payments": [{"id": str(item.id), "order_id": str(item.order_id), "provider_payment_id": item.provider_payment_id, "status": item.status,
                          "amount_cents": item.amount_cents, "currency": item.currency, "created_at": item.created_at.isoformat()} for item in payments],
            "refunds": [{"id": str(item.id), "order_id": str(item.order_id), "status": item.status, "amount_cents": item.amount_cents,
                         "currency": item.currency, "created_at": item.created_at.isoformat()} for item in refunds],
            "consultations": [{"id": str(item.id), "status": item.status, "starts_at": reservation.starts_at.isoformat(),
                               "ends_at": reservation.ends_at.isoformat(), "patient_name": item.patient_name, "contact_phone": item.contact_phone}
                              for item, reservation in consultations],
            "grants": [{"id": str(grant.id), "type": grant.grant_type, "status": grant.status, "starts_at": grant.starts_at.isoformat(), "ends_at": grant.ends_at.isoformat() if grant.ends_at else None} for grant in grants],
            "programs": [{"id": str(program.id), "status": program.status, "starts_on": program.starts_on.isoformat() if program.starts_on else None, "ends_on": program.ends_on.isoformat() if program.ends_on else None} for program in programs],
            "tasks": [{"id": str(item.id), "program_id": str(item.program_id), "title": item.title, "status": item.status, "due_at": item.due_at.isoformat()} for item in tasks]}


@router.get("/orders")
async def orders(status: str | None = Query(default=None, max_length=40), q: str = Query(default="", max_length=100), limit: int = Query(default=50, ge=1, le=100), offset: int = Query(default=0, ge=0), admin: AdminUser = Depends(current_admin), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    query = select(Order)
    if status:
        query = query.where(or_(Order.payment_state == status, Order.request_status == status, Order.service_state == status))
    if q:
        try:
            query = query.where(Order.id == uuid.UUID(q))
        except ValueError:
            query = query.join(User, User.id == Order.client_id).where(or_(User.username.ilike(f"%{q}%"), User.first_name.ilike(f"%{q}%"), User.last_name.ilike(f"%{q}%")))
    rows = (await session.scalars(query.order_by(Order.created_at.desc()).offset(offset).limit(limit))).all()
    return {"orders": [_order_data(order) for order in rows]}


@router.post("/orders", status_code=201)
async def create_manual_order(payload: ManualOrderPayload, admin: AdminUser = Depends(require_admin_csrf), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    client = await session.get(User, payload.client_id)
    pair = (await session.execute(
        select(Service, ServiceVersion)
        .join(ServiceVersion, and_(ServiceVersion.service_id == Service.id, ServiceVersion.version == Service.current_version))
        .where(Service.id == payload.service_id, Service.published.is_(True), ServiceVersion.published.is_(True))
        .with_for_update(of=Service)
    )).one_or_none()
    if client is None or pair is None:
        raise HTTPException(status_code=404, detail="Клиент или опубликованная услуга не найдены")
    service, version = pair
    order_id = uuid.uuid4()
    order = Order(
        id=order_id,
        client_id=client.id,
        service_id=service.id,
        service_version=version.version,
        source="admin",
        request_status="new",
        payment_state="unpaid",
        service_state="awaiting_booking",
        amount_cents=version.price_cents,
        currency=version.currency,
        terms_version=version.terms_version,
        assigned_admin_id=admin.id,
        idempotency_key=f"admin:{uuid.uuid4()}",
        request_fingerprint=hashlib.sha256(f"admin:{admin.id}:{order_id}".encode()).hexdigest(),
    )
    session.add(order)
    _audit(session, admin, "order.manual_create", "order", str(order.id), {"client_id": client.id, "service_id": service.id})
    await session.commit()
    return _order_data(order)


@router.patch("/orders/{order_id}/status")
async def update_order_status(order_id: uuid.UUID, payload: OrderStatusPayload, admin: AdminUser = Depends(require_admin_csrf), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    order = await session.scalar(select(Order).where(Order.id == order_id).with_for_update())
    if order is None:
        raise HTTPException(status_code=404, detail="Заявка не найдена")
    if payload.status == "accepted" and order.payment_state != "paid":
        raise HTTPException(status_code=409, detail="Нельзя принять неоплаченный заказ")
    if payload.status == "canceled" and order.payment_state in {"paid", "partial_refund"}:
        raise HTTPException(status_code=409, detail="Сначала обработайте возврат через ЮKassa")
    before = order.request_status
    order.request_status = payload.status
    order.assigned_admin_id = admin.id
    order.updated_at = _utcnow()
    _audit(session, admin, "order.status", "order", str(order.id), {"from": before, "to": payload.status})
    await session.commit()
    return _order_data(order)


@router.get("/schedule")
async def schedule(request: Request, start: date = Query(alias="from"), end: date = Query(alias="to"), timezone_name: str | None = Query(default=None, alias="timezone", max_length=100), admin: AdminUser = Depends(current_admin), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    if end < start or (end - start).days > 62:
        raise HTTPException(status_code=400, detail="Диапазон должен быть не больше 63 дней")
    timezone_setting = await session.get(AppSetting, "clinic.timezone")
    zone = _zone(timezone_name or (str(timezone_setting.setting_value.get("name")) if timezone_setting else request.app.state.settings.clinic_timezone))
    start_utc = datetime.combine(start, time.min, tzinfo=zone).astimezone(timezone.utc)
    end_utc = datetime.combine(end + timedelta(days=1), time.min, tzinfo=zone).astimezone(timezone.utc)
    rows = (await session.execute(select(AvailabilitySlot, BookingReservation, Consultation, User)
        .outerjoin(BookingReservation, BookingReservation.slot_id == AvailabilitySlot.id)
        .outerjoin(Consultation, Consultation.reservation_id == BookingReservation.id)
        .outerjoin(User, User.id == BookingReservation.client_id)
        .where(AvailabilitySlot.starts_at >= start_utc, AvailabilitySlot.starts_at < end_utc)
        .order_by(AvailabilitySlot.starts_at))).all()
    by_slot: dict[int, dict[str, object]] = {}
    for slot, reservation, consultation, user in rows:
        start_local, end_local = slot.starts_at.astimezone(zone), slot.ends_at.astimezone(zone)
        record = by_slot.setdefault(slot.id, {"id": slot.id, "starts_at": start_local.isoformat(), "ends_at": end_local.isoformat(),
            "date": start_local.date().isoformat(), "start": start_local.strftime("%H:%M"), "end": end_local.strftime("%H:%M"),
            "duration_minutes": int((slot.ends_at - slot.starts_at).total_seconds() // 60), "status": slot.status,
            "is_past": slot.starts_at <= _utcnow(), "is_available": slot.status == "free" and slot.starts_at > _utcnow(),
            "appointments": []})
        if reservation is not None:
            appointment_status = "booked" if reservation.status in {"reserved", "booked"} and (consultation is None or consultation.status not in {"canceled", "done", "no_show"}) else "cancelled"
            if appointment_status == "booked":
                record["is_available"] = False
            record["appointments"].append({"id": str(consultation.id) if consultation else str(reservation.id),
                "booking_id": str(consultation.id) if consultation else str(reservation.id),
                "patient_name": (consultation.patient_name if consultation else None) or (" ".join(filter(None, (user.first_name, user.last_name))) if user else "Клиент Mini App"),
                "patient_phone": consultation.contact_phone if consultation else "", "status": appointment_status,
                "date": start_local.date().isoformat(), "start": start_local.strftime("%H:%M"), "end": end_local.strftime("%H:%M"),
                "duration_minutes": int((slot.ends_at - slot.starts_at).total_seconds() // 60),
                "created_at": consultation.created_at.strftime("%Y-%m-%d %H:%M") if consultation else reservation.created_at.strftime("%Y-%m-%d %H:%M")})
    slots = list(by_slot.values())
    return {"timezone": zone.key, "slots": slots}


@router.post("/orders/{order_id}/schedule")
async def schedule_order(order_id: uuid.UUID, payload: ScheduleOrderPayload, admin: AdminUser = Depends(require_admin_csrf), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    order = await session.scalar(select(Order).where(Order.id == order_id).with_for_update())
    if order is None or order.payment_state not in {"paid", "partial_refund"}:
        raise HTTPException(status_code=409, detail="Заказ не найден или не оплачен")
    service = await session.get(Service, order.service_id)
    if service is None or service.service_type != "consultation":
        raise HTTPException(status_code=409, detail="Заказ не относится к консультации")
    slot = await session.scalar(select(AvailabilitySlot).where(AvailabilitySlot.id == payload.slot_id).with_for_update())
    if slot is None or slot.status != "free" or slot.starts_at <= _utcnow():
        raise HTTPException(status_code=409, detail="Свободное время не найдено")
    consultation = await session.scalar(select(Consultation).where(Consultation.order_id == order.id).with_for_update())
    old_reservation_id = consultation.reservation_id if consultation is not None else None
    overlap_query = select(BookingReservation.id).where(
        BookingReservation.specialist_id == slot.specialist_id,
        BookingReservation.status.in_(("reserved", "booked")),
        BookingReservation.starts_at < slot.ends_at,
        BookingReservation.ends_at > slot.starts_at,
    )
    if old_reservation_id is not None:
        overlap_query = overlap_query.where(BookingReservation.id != old_reservation_id)
    overlap = await session.scalar(overlap_query.limit(1))
    if overlap:
        raise HTTPException(status_code=409, detail="Это время уже занято")
    if consultation is not None:
        if old_reservation_id is not None:
            old_reservation = await session.scalar(
                select(BookingReservation).where(BookingReservation.id == old_reservation_id).with_for_update()
            )
            if old_reservation is not None and old_reservation.status in {"reserved", "booked"}:
                old_reservation.status = "canceled"
                old_reservation.expires_at = None
        await session.execute(update(BackgroundJob).where(
            BackgroundJob.job_type == "consultation_reminder",
            BackgroundJob.status.in_(("pending", "retry")),
            BackgroundJob.payload["consultation_id"].astext == str(consultation.id),
        ).values(status="canceled", updated_at=_utcnow(), last_error="Время консультации изменено"))
        await session.flush()
    reservation = BookingReservation(id=uuid.uuid4(), slot_id=slot.id, order_id=order.id, client_id=order.client_id,
        specialist_id=slot.specialist_id, starts_at=slot.starts_at, ends_at=slot.ends_at, status="booked", source="telegram")
    session.add(reservation)
    await session.flush()
    if consultation is None:
        consultation = Consultation(id=uuid.uuid4(), order_id=order.id, reservation_id=reservation.id, client_id=order.client_id,
                                    status="scheduled", meeting_instructions=payload.meeting_instructions.strip(), source="telegram")
        session.add(consultation)
        session.add(ConsultationHistory(consultation_id=consultation.id, actor_admin_id=admin.id, action="scheduled", new_reservation_id=reservation.id))
    else:
        consultation.reservation_id = reservation.id
        consultation.status = "scheduled"
        consultation.meeting_instructions = payload.meeting_instructions.strip()
        consultation.updated_at = _utcnow()
        session.add(ConsultationHistory(consultation_id=consultation.id, actor_admin_id=admin.id, action="scheduled", old_reservation_id=old_reservation_id, new_reservation_id=reservation.id))
    order.service_state = "scheduled"
    order.request_status = "accepted"
    order.updated_at = _utcnow()
    for hours_before in (24, 1):
        run_at = reservation.starts_at - timedelta(hours=hours_before)
        if run_at > _utcnow():
            await enqueue_job(
                session, job_type="consultation_reminder",
                payload={"consultation_id": str(consultation.id), "hours_before": hours_before},
                run_at=run_at,
                idempotency_key=f"consultation-reminder:{consultation.id}:{reservation.id}:{hours_before}",
            )
    _audit(session, admin, "consultation.schedule", "order", str(order.id), {"slot_id": slot.id})
    await session.commit()
    return {"order_id": str(order.id), "consultation_id": str(consultation.id), "reservation_id": str(reservation.id), "status": "scheduled"}


@router.get("/consultations")
async def consultations(status: str | None = Query(default=None, max_length=40), start: date | None = None, end: date | None = None,
                        admin: AdminUser = Depends(current_admin), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    query = select(Consultation, BookingReservation, User).outerjoin(BookingReservation, BookingReservation.id == Consultation.reservation_id).outerjoin(User, User.id == Consultation.client_id)
    if status:
        query = query.where(Consultation.status == status)
    if start:
        query = query.where(BookingReservation.starts_at >= datetime.combine(start, time.min, tzinfo=timezone.utc))
    if end:
        query = query.where(BookingReservation.starts_at < datetime.combine(end + timedelta(days=1), time.min, tzinfo=timezone.utc))
    rows = (await session.execute(query.order_by(BookingReservation.starts_at.nullslast(), Consultation.created_at.desc()).limit(500))).all()
    return {"consultations": [{"id": str(item.id), "order_id": str(item.order_id) if item.order_id else None,
        "client_id": item.client_id, "client_name": item.patient_name or (" ".join(filter(None, (user.first_name, user.last_name))) if user else ""),
        "phone": item.contact_phone, "status": item.status,
        "starts_at": reservation.starts_at.isoformat() if reservation else None, "ends_at": reservation.ends_at.isoformat() if reservation else None,
        "instructions": item.meeting_instructions} for item, reservation, user in rows]}


def _legacy_appointment(item: Consultation, reservation: BookingReservation | None, zone: ZoneInfo) -> dict[str, object]:
    starts = reservation.starts_at.astimezone(zone) if reservation else None
    ends = reservation.ends_at.astimezone(zone) if reservation else None
    return {"id": str(item.id), "booking_id": str(item.id), "patient_name": item.patient_name or "Клиент Mini App",
            "patient_phone": item.contact_phone or "", "status": "booked" if item.status in {"scheduled", "moved"} else "cancelled" if item.status == "canceled" else item.status,
            "date": starts.date().isoformat() if starts else "", "start": starts.strftime("%H:%M") if starts else "", "end": ends.strftime("%H:%M") if ends else "",
            "duration_minutes": int((reservation.ends_at - reservation.starts_at).total_seconds() // 60) if reservation else 0,
            "created_at": item.created_at.astimezone(zone).strftime("%Y-%m-%d %H:%M") if item.created_at else ""}


@router.get("/appointments")
async def legacy_admin_appointments(request: Request, page: int = Query(default=1, ge=1), per_page: int = Query(default=25, ge=1, le=100),
                                    period: str = Query(default="upcoming", pattern="^(upcoming|past|all|range)$"),
                                    q: str = Query(default="", max_length=100), start: date | None = Query(default=None, alias="from"),
                                    end: date | None = Query(default=None, alias="to"), admin: AdminUser = Depends(current_admin),
                                    session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    timezone_setting = await session.get(AppSetting, "clinic.timezone")
    zone = _zone(str(timezone_setting.setting_value.get("name")) if timezone_setting else request.app.state.settings.clinic_timezone)
    query = select(Consultation, BookingReservation).outerjoin(BookingReservation, BookingReservation.id == Consultation.reservation_id)
    now = _utcnow()
    if period == "upcoming":
        query = query.where(Consultation.status.in_(("scheduled", "moved")), BookingReservation.starts_at >= now)
    elif period == "past":
        query = query.where(or_(BookingReservation.starts_at < now, Consultation.status.in_(("done", "no_show", "canceled"))))
    if period == "range":
        if start is None or end is None or end < start or (end - start).days > 366:
            raise HTTPException(status_code=400, detail="Укажите допустимый период")
        start_at = datetime.combine(start, time.min, tzinfo=zone).astimezone(timezone.utc)
        end_at = datetime.combine(end + timedelta(days=1), time.min, tzinfo=zone).astimezone(timezone.utc)
        query = query.where(BookingReservation.starts_at >= start_at, BookingReservation.starts_at < end_at)
    if q.strip():
        term = f"%{q.strip()}%"
        query = query.where(or_(Consultation.patient_name.ilike(term), Consultation.contact_phone.ilike(term), Consultation.legacy_id.ilike(term)))
    total = await session.scalar(select(func.count()).select_from(query.subquery()))
    rows = (await session.execute(query.order_by(BookingReservation.starts_at.desc().nullslast(), Consultation.created_at.desc()).offset((page - 1) * per_page).limit(per_page))).all()
    items = [_legacy_appointment(item, reservation, zone) for item, reservation in rows]
    return {"items": items, "page": page, "per_page": per_page, "total": int(total or 0), "pages": max(1, (int(total or 0) + per_page - 1) // per_page)}


@router.get("/appointments/{consultation_id}")
async def legacy_admin_appointment_detail(consultation_id: uuid.UUID, request: Request, admin: AdminUser = Depends(current_admin),
                                          session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    item = await session.get(Consultation, consultation_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Запись не найдена")
    reservation = await session.get(BookingReservation, item.reservation_id) if item.reservation_id else None
    return _legacy_appointment(item, reservation, await _clinic_zone(session, request))


@router.get("/consultation-change-requests")
async def consultation_change_requests(admin: AdminUser = Depends(current_admin), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    rows = (await session.execute(
        select(ConsultationChangeRequest, Consultation, User)
        .join(Consultation, Consultation.id == ConsultationChangeRequest.consultation_id)
        .outerjoin(User, User.id == ConsultationChangeRequest.client_id)
        .where(ConsultationChangeRequest.status == "pending")
        .order_by(ConsultationChangeRequest.created_at)
        .limit(200)
    )).all()
    return {"requests": [{
        "id": str(change.id), "consultation_id": str(consultation.id), "client_id": change.client_id,
        "client_name": " ".join(part for part in ((user.first_name if user else None), (user.last_name if user else None)) if part),
        "request_type": change.request_type, "status": change.status,
        "created_at": change.created_at.isoformat() if change.created_at else None,
    } for change, consultation, user in rows]}


@router.patch("/consultation-change-requests/{change_request_id}")
async def reject_consultation_change_request(change_request_id: uuid.UUID, payload: ChangeRequestStatusPayload,
                                             admin: AdminUser = Depends(require_admin_csrf),
                                             session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    change = await session.scalar(select(ConsultationChangeRequest).where(
        ConsultationChangeRequest.id == change_request_id,
    ).with_for_update())
    if change is None or change.status != "pending":
        raise HTTPException(status_code=404, detail="Активный запрос не найден")
    change.status = payload.status
    change.reviewed_by_admin_id = admin.id
    change.reviewed_at = _utcnow()
    _audit(session, admin, "consultation.change_request.rejected", "consultation_change_request", str(change.id), {"request_type": change.request_type})
    await session.commit()
    return {"id": str(change.id), "status": change.status}


@router.post("/appointments/{consultation_id}/cancel")
async def legacy_admin_cancel(consultation_id: uuid.UUID, payload: dict, admin: AdminUser = Depends(require_admin_csrf),
                              session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    reopen = payload.get("reopen_slot") if isinstance(payload, dict) else None
    if not isinstance(reopen, bool):
        raise HTTPException(status_code=400, detail="Укажите, нужно ли снова открыть время")
    item = await session.scalar(select(Consultation).where(Consultation.id == consultation_id).with_for_update())
    if item is None or item.status not in {"scheduled", "moved"}:
        raise HTTPException(status_code=409, detail="Запись уже отменена или изменена")
    reservation = await session.scalar(select(BookingReservation).where(BookingReservation.id == item.reservation_id).with_for_update()) if item.reservation_id else None
    if reservation:
        reservation.status = "canceled"
        reservation.expires_at = None
        if reservation.slot_id:
            slot = await session.get(AvailabilitySlot, reservation.slot_id)
            if slot:
                slot.status = "free" if reopen else "closed"
                slot.updated_at = _utcnow()
    item.status = "canceled"
    item.updated_at = _utcnow()
    if item.order_id:
        order = await session.get(Order, item.order_id)
        if order:
            order.service_state = "canceled"
            order.updated_at = _utcnow()
    session.add(ConsultationHistory(consultation_id=item.id, actor_admin_id=admin.id, action="canceled", old_reservation_id=item.reservation_id, detail={"reopen_slot": reopen}))
    await session.execute(update(ConsultationChangeRequest).where(
        ConsultationChangeRequest.consultation_id == item.id,
        ConsultationChangeRequest.request_type == "cancel",
        ConsultationChangeRequest.status == "pending",
    ).values(status="approved", reviewed_by_admin_id=admin.id, reviewed_at=_utcnow()))
    await session.execute(update(BackgroundJob).where(BackgroundJob.status.in_(("pending", "retry")), BackgroundJob.payload["consultation_id"].astext == str(item.id)).values(status="canceled", updated_at=_utcnow()))
    _audit(session, admin, "consultation.cancel", "consultation", str(item.id), {"reopen_slot": reopen})
    await session.commit()
    return {"id": str(item.id), "status": item.status}


@router.patch("/consultations/{consultation_id}/status")
async def update_consultation_status(consultation_id: uuid.UUID, payload: ConsultationStatusPayload,
                                    admin: AdminUser = Depends(require_admin_csrf), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    item = await session.scalar(select(Consultation).where(Consultation.id == consultation_id).with_for_update())
    if item is None or item.status not in {"scheduled", "moved", "awaiting_booking", "time_review"}:
        raise HTTPException(status_code=409, detail="Запись нельзя изменить в текущем статусе")
    old_reservation_id = item.reservation_id
    if payload.status == "canceled" and item.reservation_id:
        reservation = await session.scalar(select(BookingReservation).where(BookingReservation.id == item.reservation_id).with_for_update())
        if reservation and reservation.status in {"booked", "reserved"}:
            reservation.status = "canceled"
            reservation.expires_at = None
    if payload.status == "canceled":
        await session.execute(update(ConsultationChangeRequest).where(
            ConsultationChangeRequest.consultation_id == item.id,
            ConsultationChangeRequest.request_type == "cancel",
            ConsultationChangeRequest.status == "pending",
        ).values(status="approved", reviewed_by_admin_id=admin.id, reviewed_at=_utcnow()))
    item.status = payload.status
    item.updated_at = _utcnow()
    if item.order_id:
        order = await session.scalar(select(Order).where(Order.id == item.order_id).with_for_update())
        if order:
            order.service_state = payload.status
            order.updated_at = _utcnow()
    session.add(ConsultationHistory(consultation_id=item.id, actor_admin_id=admin.id, action=payload.status, old_reservation_id=old_reservation_id))
    _audit(session, admin, "consultation.status", "consultation", str(item.id), {"status": payload.status})
    await session.commit()
    return {"id": str(item.id), "status": item.status}


@router.post("/consultations/{consultation_id}/move")
async def move_consultation(consultation_id: uuid.UUID, payload: MoveConsultationPayload,
                           admin: AdminUser = Depends(require_admin_csrf), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    item = await session.scalar(select(Consultation).where(Consultation.id == consultation_id).with_for_update())
    if item is None or item.status not in {"scheduled", "moved", "awaiting_booking", "time_review"}:
        raise HTTPException(status_code=409, detail="Запись нельзя перенести в текущем статусе")
    slot = await session.scalar(select(AvailabilitySlot).where(AvailabilitySlot.id == payload.slot_id).with_for_update())
    if slot is None or slot.status != "free" or slot.starts_at <= _utcnow():
        raise HTTPException(status_code=409, detail="Новое время недоступно")
    await session.execute(update(BookingReservation).where(
        BookingReservation.specialist_id == slot.specialist_id,
        BookingReservation.status == "reserved",
        BookingReservation.expires_at <= _utcnow(),
        BookingReservation.starts_at < slot.ends_at,
        BookingReservation.ends_at > slot.starts_at,
    ).values(status="released", expires_at=None))
    overlap = await session.scalar(select(BookingReservation.id).where(BookingReservation.specialist_id == slot.specialist_id,
        or_(BookingReservation.status == "booked", and_(BookingReservation.status == "reserved", BookingReservation.expires_at > _utcnow())),
        BookingReservation.starts_at < slot.ends_at, BookingReservation.ends_at > slot.starts_at).limit(1))
    if overlap:
        raise HTTPException(status_code=409, detail="Новое время уже занято")
    old_id = item.reservation_id
    if old_id:
        old = await session.scalar(select(BookingReservation).where(BookingReservation.id == old_id).with_for_update())
        if old and old.status in {"reserved", "booked"}:
            old.status = "canceled"
            old.expires_at = None
    new_reservation = BookingReservation(id=uuid.uuid4(), slot_id=slot.id, order_id=item.order_id, client_id=item.client_id,
        specialist_id=slot.specialist_id, starts_at=slot.starts_at, ends_at=slot.ends_at, status="booked", source=item.source)
    session.add(new_reservation)
    await session.flush()
    item.reservation_id = new_reservation.id
    item.status = "scheduled"
    if payload.meeting_instructions is not None:
        item.meeting_instructions = payload.meeting_instructions.strip()
    item.updated_at = _utcnow()
    session.add(ConsultationHistory(consultation_id=item.id, actor_admin_id=admin.id, action="moved", old_reservation_id=old_id, new_reservation_id=new_reservation.id))
    await session.execute(update(ConsultationChangeRequest).where(
        ConsultationChangeRequest.consultation_id == item.id,
        ConsultationChangeRequest.request_type == "reschedule",
        ConsultationChangeRequest.status == "pending",
    ).values(status="approved", reviewed_by_admin_id=admin.id, reviewed_at=_utcnow()))
    await session.execute(update(BackgroundJob).where(BackgroundJob.status.in_(("pending", "retry")),
        BackgroundJob.payload["consultation_id"].astext == str(item.id)).values(status="canceled", updated_at=_utcnow()))
    for hours in (24, 1):
        run_at = new_reservation.starts_at - timedelta(hours=hours)
        if run_at > _utcnow():
            await enqueue_job(session, job_type="consultation_reminder", payload={"consultation_id": str(item.id), "hours_before": hours},
                              run_at=run_at, idempotency_key=f"consultation-reminder:{item.id}:{new_reservation.id}:{hours}")
    if item.order_id:
        order = await session.get(Order, item.order_id)
        if order:
            order.service_state = "scheduled"
            order.updated_at = _utcnow()
    _audit(session, admin, "consultation.move", "consultation", str(item.id), {"old_reservation_id": str(old_id) if old_id else None, "new_reservation_id": str(new_reservation.id)})
    await session.commit()
    return {"id": str(item.id), "reservation_id": str(new_reservation.id), "starts_at": new_reservation.starts_at.isoformat(), "status": item.status}


@router.post("/slots", status_code=201)
async def create_slot(payload: SlotPayload, admin: AdminUser = Depends(require_admin_csrf), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    await session.execute(text("SELECT pg_advisory_xact_lock(hashtextextended('anar-admin-slots',0))"))
    if payload.starts_at.tzinfo is None or payload.ends_at.tzinfo is None or payload.starts_at >= payload.ends_at or payload.starts_at <= _utcnow():
        raise HTTPException(status_code=400, detail="Укажите корректный интервал в будущем с часовым поясом")
    starts, ends = payload.starts_at.astimezone(timezone.utc), payload.ends_at.astimezone(timezone.utc)
    conflict = await session.scalar(select(AvailabilitySlot.id).where(AvailabilitySlot.specialist_id == payload.specialist_id, AvailabilitySlot.starts_at < ends, AvailabilitySlot.ends_at > starts).limit(1))
    reservation_conflict = await session.scalar(select(BookingReservation.id).where(
        BookingReservation.specialist_id == payload.specialist_id, BookingReservation.status.in_(("reserved", "booked")),
        BookingReservation.starts_at < ends, BookingReservation.ends_at > starts).limit(1))
    if conflict or reservation_conflict:
        raise HTTPException(status_code=409, detail="Время пересекается с существующим интервалом")
    slot = AvailabilitySlot(specialist_id=payload.specialist_id, starts_at=starts, ends_at=ends, status=payload.status, created_by_admin_id=admin.id)
    session.add(slot)
    _audit(session, admin, "schedule.slot.create", "availability_slot", "new", {"starts_at": starts.isoformat(), "ends_at": ends.isoformat(), "status": payload.status})
    try:
        await session.commit()
    except IntegrityError as error:
        await session.rollback()
        raise HTTPException(status_code=409, detail="Интервал уже существует") from error
    return {"id": slot.id, "starts_at": slot.starts_at.isoformat(), "ends_at": slot.ends_at.isoformat(), "status": slot.status}


@router.post("/slots/bulk", status_code=201)
async def create_slots_bulk(payload: dict, request: Request, admin: AdminUser = Depends(require_admin_csrf), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    zone = await _clinic_zone(session, request)
    try:
        candidates = generate_slot_candidates(payload, zone)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    await session.execute(text("SELECT pg_advisory_xact_lock(hashtextextended('anar-admin-slots',0))"))
    now = _utcnow()
    created = []
    try:
        for candidate in candidates:
            starts = datetime.fromtimestamp(candidate["starts_at"], timezone.utc)
            ends = datetime.fromtimestamp(candidate["ends_at"], timezone.utc)
            if starts <= now:
                raise HTTPException(status_code=400, detail="Нельзя создать время в прошлом")
            conflict = await session.scalar(select(AvailabilitySlot.id).where(AvailabilitySlot.starts_at < ends, AvailabilitySlot.ends_at > starts).limit(1))
            reservation_conflict = await session.scalar(select(BookingReservation.id).where(BookingReservation.status.in_(("reserved", "booked")),
                BookingReservation.starts_at < ends, BookingReservation.ends_at > starts).limit(1))
            if conflict or reservation_conflict:
                raise HTTPException(status_code=409, detail={"conflicts": [{"date": candidate["date"], "start": candidate["start"], "end": candidate["end"]}]})
            slot = AvailabilitySlot(specialist_id=1, starts_at=starts, ends_at=ends, status="free", created_by_admin_id=admin.id)
            session.add(slot)
            created.append((slot, candidate))
        for slot, candidate in created:
            await session.flush()
            _audit(session, admin, "schedule.slot.create", "availability_slot", str(slot.id), {"starts_at": slot.starts_at.isoformat(), "ends_at": slot.ends_at.isoformat()})
        await session.commit()
    except IntegrityError as error:
        await session.rollback()
        raise HTTPException(status_code=409, detail="Время пересекается с изменённым расписанием") from error
    return {"slots": [{"id": slot.id, "date": candidate["date"], "start": candidate["start"], "end": candidate["end"],
                       "duration_minutes": candidate["duration_minutes"], "is_available": True, "is_past": False, "appointments": []} for slot, candidate in created]}


@router.patch("/slots/{slot_id}")
async def update_slot(slot_id: int, payload: SlotStatusPayload, request: Request, admin: AdminUser = Depends(require_admin_csrf), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    await session.execute(text("SELECT pg_advisory_xact_lock(hashtextextended('anar-admin-slots',0))"))
    slot = await session.scalar(select(AvailabilitySlot).where(AvailabilitySlot.id == slot_id).with_for_update())
    if slot is None:
        raise HTTPException(status_code=404, detail="Интервал не найден")
    provided = payload.model_dump(exclude_unset=True)
    has_time = any(key in provided for key in ("date", "start", "end"))
    if not provided or ("status" in provided and "is_available" in provided) or has_time and not all(key in provided for key in ("date", "start", "end")):
        raise HTTPException(status_code=400, detail="Укажите допустимое изменение интервала")
    if "is_available" in provided and payload.is_available is None:
        raise HTTPException(status_code=400, detail="Доступность должна быть логическим значением")
    if has_time:
        history = await session.scalar(select(BookingReservation.id).where(BookingReservation.slot_id == slot.id).limit(1))
        if history:
            raise HTTPException(status_code=409, detail="Интервал с историей записей нельзя переносить")
        zone = await _clinic_zone(session, request)
        try:
            candidate = generate_slot_candidates({"mode": "single", "date": payload.date.isoformat(), "start": payload.start, "end": payload.end}, zone)[0]
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        starts = datetime.fromtimestamp(candidate["starts_at"], timezone.utc)
        ends = datetime.fromtimestamp(candidate["ends_at"], timezone.utc)
        slot_conflict = await session.scalar(select(AvailabilitySlot.id).where(AvailabilitySlot.id != slot.id,
            AvailabilitySlot.specialist_id == slot.specialist_id, AvailabilitySlot.starts_at < ends, AvailabilitySlot.ends_at > starts).limit(1))
        reservation_conflict = await session.scalar(select(BookingReservation.id).where(
            BookingReservation.specialist_id == slot.specialist_id, BookingReservation.status.in_(("reserved", "booked")),
            BookingReservation.starts_at < ends, BookingReservation.ends_at > starts).limit(1))
        if starts <= _utcnow() or slot_conflict or reservation_conflict:
            raise HTTPException(status_code=409, detail="Новое время занято или находится в прошлом")
        slot.starts_at, slot.ends_at = starts, ends
    active = await session.scalar(select(BookingReservation.id).where(BookingReservation.slot_id == slot.id, BookingReservation.status.in_(("reserved", "booked"))))
    status = payload.status if payload.status is not None else ("free" if payload.is_available is True else "closed" if payload.is_available is False else slot.status)
    if active and status == "closed":
        raise HTTPException(status_code=409, detail="Зарезервированный или занятый интервал нельзя закрыть")
    before = slot.status
    slot.status = status
    slot.updated_at = _utcnow()
    _audit(session, admin, "schedule.slot.update", "availability_slot", str(slot.id), {"from": before, "to": status})
    await session.commit()
    return {"id": slot.id, "status": slot.status, "is_available": slot.status == "free"}


@router.delete("/slots/{slot_id}", status_code=204)
async def delete_slot(slot_id: int, admin: AdminUser = Depends(require_admin_csrf), session: AsyncSession = Depends(get_session)) -> None:
    _owner(admin)
    await session.execute(text("SELECT pg_advisory_xact_lock(hashtextextended('anar-admin-slots',0))"))
    slot = await session.scalar(select(AvailabilitySlot).where(AvailabilitySlot.id == slot_id).with_for_update())
    if slot is None:
        raise HTTPException(status_code=404, detail="Интервал не найден")
    historic = await session.scalar(select(BookingReservation.id).where(BookingReservation.slot_id == slot.id).limit(1))
    if historic:
        raise HTTPException(status_code=409, detail="Интервал с историей записей нельзя удалить")
    _audit(session, admin, "schedule.slot.delete", "availability_slot", str(slot.id), {"starts_at": slot.starts_at.isoformat(), "ends_at": slot.ends_at.isoformat()})
    await session.delete(slot)
    await session.commit()


@router.get("/services")
async def admin_services(admin: AdminUser = Depends(current_admin), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    rows = (await session.execute(select(Service, ServiceVersion).join(ServiceVersion, and_(ServiceVersion.service_id == Service.id, ServiceVersion.version == Service.current_version)).order_by(Service.id))).all()
    return {"services": [{"id": service.id, "slug": service.slug, "type": service.service_type, "version": version.version, "title": version.title,
                          "description": version.description, "price_cents": version.price_cents, "currency": version.currency, "terms_version": version.terms_version,
                          "duration_days": version.duration_days, "consultation_minutes": version.consultation_minutes, "capacity": version.capacity, "published": service.published and version.published} for service, version in rows]}


@router.get("/settings")
async def admin_settings(admin: AdminUser = Depends(current_admin), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    rows = (await session.scalars(select(AppSetting))).all()
    values = {item.setting_key: item.setting_value for item in rows}
    return {"booking_allow_without_slot": bool(values.get("booking.allow_without_slot", {}).get("enabled", False)),
            "clinic_timezone": values.get("clinic.timezone", {}).get("name", "Europe/Moscow"),
            "reservation_ttl_seconds": int(values.get("booking.reservation_ttl_seconds", {}).get("value", 900)),
            "clinic_contacts": values.get("clinic.contacts", {}),
            "notification_templates": values.get("notification.templates", {})}


@router.patch("/settings")
async def update_settings(payload: SettingsPayload, admin: AdminUser = Depends(require_admin_csrf), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    if payload.clinic_timezone:
        _zone(payload.clinic_timezone)
    allowed_contacts = {"phone", "email", "website"}
    if payload.clinic_contacts is not None:
        if set(payload.clinic_contacts) - allowed_contacts or any(not isinstance(value, str) or len(value) > 500 for value in payload.clinic_contacts.values()):
            raise HTTPException(status_code=400, detail="Некорректные контактные данные")
        website = payload.clinic_contacts.get("website", "").strip()
        if website and not website.startswith(("https://", "http://")):
            raise HTTPException(status_code=400, detail="Ссылка сайта должна начинаться с http:// или https://")
    allowed_templates = {"consultation_reminder", "task_reminder", "weekly_checkin", "program_ending"}
    if payload.notification_templates is not None:
        if set(payload.notification_templates) - allowed_templates or any(not isinstance(value, str) or len(value) > 500 for value in payload.notification_templates.values()):
            raise HTTPException(status_code=400, detail="Некорректные шаблоны уведомлений")
    updates: dict[str, dict[str, object]] = {}
    if payload.booking_allow_without_slot is not None:
        updates["booking.allow_without_slot"] = {"enabled": payload.booking_allow_without_slot}
    if payload.clinic_timezone is not None:
        updates["clinic.timezone"] = {"name": payload.clinic_timezone}
    if payload.reservation_ttl_seconds is not None:
        updates["booking.reservation_ttl_seconds"] = {"value": payload.reservation_ttl_seconds}
    if payload.clinic_contacts is not None:
        updates["clinic.contacts"] = {key: value.strip() for key, value in payload.clinic_contacts.items()}
    if payload.notification_templates is not None:
        updates["notification.templates"] = {key: value.strip() for key, value in payload.notification_templates.items()}
    for key, value in updates.items():
        item = await session.get(AppSetting, key)
        if item is None:
            session.add(AppSetting(setting_key=key, setting_value=value, updated_by_admin_id=admin.id))
        else:
            item.setting_value = value
            item.updated_by_admin_id = admin.id
            item.updated_at = _utcnow()
    _audit(session, admin, "settings.update", "app_settings", ",".join(updates))
    await session.commit()
    return {"updated": list(updates)}


@router.put("/services/{service_id}")
async def update_service(service_id: int, payload: ServicePayload, admin: AdminUser = Depends(require_admin_csrf), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    service = await session.scalar(select(Service).where(Service.id == service_id).with_for_update())
    if service is None:
        raise HTTPException(status_code=404, detail="Услуга не найдена")
    current = await session.scalar(select(ServiceVersion).where(ServiceVersion.service_id == service.id, ServiceVersion.version == service.current_version))
    if current is None:
        raise HTTPException(status_code=409, detail="Текущая версия услуги отсутствует")
    if payload.terms_version != current.terms_version:
        raise HTTPException(status_code=409, detail="Условия услуги изменились. Обновите карточку и повторите сохранение")
    fields = payload.model_fields_set
    version = ServiceVersion(service_id=service.id, version=service.current_version + 1, title=payload.title.strip(), description=payload.description.strip(),
                             price_cents=payload.price_cents, currency="RUB", terms_version=current.terms_version,
                             duration_days=payload.duration_days if "duration_days" in fields else current.duration_days,
                             consultation_minutes=payload.consultation_minutes if "consultation_minutes" in fields else current.consultation_minutes,
                             capacity=payload.capacity if "capacity" in fields else current.capacity, published=payload.published)
    before = {"version": current.version, "price_cents": current.price_cents, "published": current.published}
    service.current_version = version.version
    service.published = payload.published
    service.updated_at = _utcnow()
    session.add(version)
    _audit(session, admin, "service.version.create", "service", str(service.id), {"before": before, "version": version.version, "price_cents": version.price_cents, "published": version.published})
    await session.commit()
    return {"id": service.id, "version": version.version, "title": version.title, "price_cents": version.price_cents, "published": version.published}


@router.get("/programs")
async def admin_programs(status: str | None = Query(default=None, max_length=30), client_id: int | None = Query(default=None, gt=0), admin: AdminUser = Depends(current_admin), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    query = select(Program)
    if status:
        query = query.where(Program.status == status)
    if client_id:
        query = query.where(Program.client_id == client_id)
    rows = (await session.scalars(query.order_by(Program.created_at.desc()).limit(200))).all()
    return {"programs": [{"id": str(item.id), "order_id": str(item.order_id), "client_id": item.client_id, "status": item.status, "duration_days": item.duration_days,
                          "starts_on": item.starts_on.isoformat() if item.starts_on else None, "ends_on": item.ends_on.isoformat() if item.ends_on else None,
                          "next_review_at": item.next_review_at.isoformat() if item.next_review_at else None} for item in rows]}


@router.post("/programs/{program_id}/start")
async def start_program(program_id: uuid.UUID, payload: StartProgramPayload, admin: AdminUser = Depends(require_admin_csrf), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    program = await session.scalar(select(Program).where(Program.id == program_id).with_for_update())
    if not program or program.status != "awaiting_start":
        raise HTTPException(status_code=409, detail="Программу нельзя запустить в текущем статусе")
    program.starts_on = payload.starts_on
    program.ends_on = payload.starts_on + timedelta(days=program.duration_days - 1)
    program.status = "active"
    program.updated_at = _utcnow()
    order = await session.get(Order, program.order_id)
    if order is not None:
        order.service_state = "active"
        order.updated_at = _utcnow()
    templates = (await session.scalars(select(TaskTemplate).where(TaskTemplate.active.is_(True)).order_by(TaskTemplate.due_offset_days))).all()
    for template in templates:
        due = datetime.combine(payload.starts_on + timedelta(days=template.due_offset_days), time(hour=12), tzinfo=timezone.utc)
        recurrence = template.recurrence_days or 0
        while due.date() <= program.ends_on:
            task = TaskInstance(id=uuid.uuid4(), program_id=program.id, template_id=template.id, title=template.title,
                                description=template.description, due_at=due, status="pending")
            session.add(task)
            await _enqueue_task_reminder(session, task, suffix=f"template:{template.version}")
            if recurrence <= 0:
                break
            due += timedelta(days=recurrence)
    user = await session.get(User, program.client_id)
    if user is not None:
        zone = _zone(user.timezone)
        program.next_review_at = datetime.combine(payload.starts_on + timedelta(days=6), time(hour=10), tzinfo=zone).astimezone(timezone.utc)
        active_program = await session.scalar(select(Program.id).where(Program.client_id == user.id, Program.id != program.id, Program.status.in_(("active", "paused"))).limit(1))
        if active_program:
            raise HTTPException(status_code=409, detail="Сначала завершите текущее сопровождение")
        for week in range(1, program.duration_days // 7 + 1):
            reminder_date = payload.starts_on + timedelta(days=week * 7 - 1)
            run_at = datetime.combine(reminder_date, time(hour=10), tzinfo=zone).astimezone(timezone.utc)
            if run_at > _utcnow():
                await enqueue_job(session, job_type="program_weekly_reminder", payload={"program_id": str(program.id), "week": week},
                                  run_at=run_at, idempotency_key=f"program-weekly:{program.id}:{week}")
        for days_before in (7, 3, 1):
            reminder_date = program.ends_on - timedelta(days=days_before)
            run_at = datetime.combine(reminder_date, time(hour=10), tzinfo=zone).astimezone(timezone.utc)
            if run_at > _utcnow():
                await enqueue_job(session, job_type="program_ending_reminder", payload={"program_id": str(program.id), "days_before": days_before},
                                  run_at=run_at, idempotency_key=f"program-ending:{program.id}:{days_before}")
    _audit(session, admin, "program.start", "program", str(program.id), {"starts_on": program.starts_on.isoformat(), "ends_on": program.ends_on.isoformat()})
    await session.commit()
    return {"id": str(program.id), "status": program.status, "starts_on": program.starts_on.isoformat(), "ends_on": program.ends_on.isoformat()}


@router.post("/programs/{program_id}/pause")
async def pause_program(program_id: uuid.UUID, admin: AdminUser = Depends(require_admin_csrf), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    program = await session.scalar(select(Program).where(Program.id == program_id).with_for_update())
    if not program or program.status != "active":
        raise HTTPException(status_code=409, detail="Программу нельзя приостановить")
    today = _utcnow().date()
    session.add(PauseInterval(program_id=program.id, starts_on=today, created_by_admin_id=admin.id))
    program.status = "paused"
    program.updated_at = _utcnow()
    order = await session.get(Order, program.order_id)
    if order is not None:
        order.service_state = "paused"
        order.updated_at = _utcnow()
    await _cancel_program_reminders(session, program.id)
    _audit(session, admin, "program.pause", "program", str(program.id), {"starts_on": today.isoformat()})
    await session.commit()
    return {"id": str(program.id), "status": program.status}


@router.post("/programs/{program_id}/resume")
async def resume_program(program_id: uuid.UUID, admin: AdminUser = Depends(require_admin_csrf), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    program = await session.scalar(select(Program).where(Program.id == program_id).with_for_update())
    if not program or program.status != "paused":
        raise HTTPException(status_code=409, detail="Программу нельзя возобновить")
    pause = await session.scalar(select(PauseInterval).where(PauseInterval.program_id == program.id, PauseInterval.ends_on.is_(None)).order_by(PauseInterval.starts_on.desc()).limit(1).with_for_update())
    if pause is None:
        raise HTTPException(status_code=409, detail="Период паузы не найден")
    today = _utcnow().date()
    pause.ends_on = max(pause.starts_on, today - timedelta(days=1))
    paused_days = max(0, (pause.ends_on - pause.starts_on).days + 1)
    await _cancel_program_reminders(session, program.id)
    if program.ends_on:
        program.ends_on += timedelta(days=paused_days)
    if paused_days:
        tasks = (await session.scalars(select(TaskInstance).where(
            TaskInstance.program_id == program.id,
            TaskInstance.due_at >= datetime.combine(pause.starts_on, time.min, tzinfo=timezone.utc),
        ).with_for_update())).all()
        for task in tasks:
            task.due_at += timedelta(days=paused_days)
            task.updated_at = _utcnow()
        if program.next_review_at:
            program.next_review_at += timedelta(days=paused_days)
    program.status = "active"
    program.updated_at = _utcnow()
    order = await session.get(Order, program.order_id)
    if order is not None:
        order.service_state = "active"
        order.updated_at = _utcnow()
    tasks = (await session.scalars(select(TaskInstance).where(TaskInstance.program_id == program.id, TaskInstance.status == "pending"))).all()
    for task in tasks:
        await _enqueue_task_reminder(session, task, suffix=f"resume:{pause.id}")
    user = await session.get(User, program.client_id) if program.client_id else None
    if user is not None and program.starts_on and program.ends_on:
        zone = _zone(user.timezone)
        intervals = (await session.scalars(select(PauseInterval).where(
            PauseInterval.program_id == program.id, PauseInterval.ends_on.is_not(None),
        ))).all()
        total_paused_days = sum((interval.ends_on - interval.starts_on).days + 1 for interval in intervals if interval.ends_on)
        for week in range(1, program.duration_days // 7 + 1):
            reminder_date = program.starts_on + timedelta(days=week * 7 - 1 + total_paused_days)
            run_at = datetime.combine(reminder_date, time(hour=10), tzinfo=zone).astimezone(timezone.utc)
            if run_at > _utcnow():
                await enqueue_job(session, job_type="program_weekly_reminder", payload={"program_id": str(program.id), "week": week},
                                  run_at=run_at, idempotency_key=f"program-weekly:{program.id}:{pause.id}:{week}")
        for days_before in (7, 3, 1):
            reminder_date = program.ends_on - timedelta(days=days_before)
            run_at = datetime.combine(reminder_date, time(hour=10), tzinfo=zone).astimezone(timezone.utc)
            if run_at > _utcnow():
                await enqueue_job(session, job_type="program_ending_reminder", payload={"program_id": str(program.id), "days_before": days_before},
                                  run_at=run_at, idempotency_key=f"program-ending:{program.id}:{pause.id}:{days_before}")
    _audit(session, admin, "program.resume", "program", str(program.id), {"paused_days": paused_days, "ends_on": program.ends_on.isoformat() if program.ends_on else None})
    await session.commit()
    return {"id": str(program.id), "status": program.status, "ends_on": program.ends_on.isoformat() if program.ends_on else None}


@router.post("/programs/{program_id}/finish")
async def finish_program(program_id: uuid.UUID, admin: AdminUser = Depends(require_admin_csrf), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    program = await session.scalar(select(Program).where(Program.id == program_id).with_for_update())
    if not program or program.status not in {"active", "paused", "awaiting_start"}:
        raise HTTPException(status_code=409, detail="Программу нельзя завершить")
    await _cancel_program_reminders(session, program.id)
    program.status = "completed"
    program.updated_at = _utcnow()
    order = await session.get(Order, program.order_id)
    if order is not None:
        order.service_state = "completed"
        order.updated_at = _utcnow()
    _audit(session, admin, "program.finish", "program", str(program.id))
    await session.commit()
    return {"id": str(program.id), "status": program.status}


@router.patch("/programs/{program_id}/review")
async def update_program_review(program_id: uuid.UUID, payload: ProgramReviewPayload, admin: AdminUser = Depends(require_admin_csrf),
                                session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    program = await session.scalar(select(Program).where(Program.id == program_id).with_for_update())
    if not program or program.status not in {"active", "paused"}:
        raise HTTPException(status_code=409, detail="Разбор доступен только для запущенного сопровождения")
    if payload.next_review_at is not None and payload.next_review_at.tzinfo is None:
        raise HTTPException(status_code=400, detail="Дата следующего разбора должна содержать часовой пояс")
    previous = program.next_review_at.isoformat() if program.next_review_at else None
    program.next_review_at = payload.next_review_at.astimezone(timezone.utc) if payload.next_review_at else None
    program.updated_at = _utcnow()
    reviewed_at = _utcnow()
    _audit(session, admin, "program.review", "program", str(program.id), {
        "reviewed_at": reviewed_at.isoformat(), "previous_next_review_at": previous,
        "next_review_at": program.next_review_at.isoformat() if program.next_review_at else None,
    })
    await session.commit()
    return {"id": str(program.id), "reviewed_at": reviewed_at.isoformat(),
            "next_review_at": program.next_review_at.isoformat() if program.next_review_at else None}


@router.get("/task-templates")
async def task_templates(admin: AdminUser = Depends(current_admin), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    rows = (await session.scalars(select(TaskTemplate).order_by(TaskTemplate.due_offset_days))).all()
    return {"templates": [{"id": str(row.id), "title": row.title, "description": row.description, "due_offset_days": row.due_offset_days, "recurrence_days": row.recurrence_days, "active": row.active, "version": row.version} for row in rows]}


@router.post("/task-templates", status_code=201)
async def create_task_template(payload: TaskTemplatePayload, admin: AdminUser = Depends(require_admin_csrf), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    item = TaskTemplate(title=payload.title.strip(), description=payload.description.strip(), due_offset_days=payload.due_offset_days, recurrence_days=payload.recurrence_days, active=payload.active)
    session.add(item)
    _audit(session, admin, "task_template.create", "task_template", "new", {"title": item.title})
    await session.commit()
    return {"id": str(item.id), "version": item.version}


@router.put("/task-templates/{template_id}")
async def update_task_template(template_id: uuid.UUID, payload: TaskTemplatePayload, admin: AdminUser = Depends(require_admin_csrf), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    item = await session.scalar(select(TaskTemplate).where(TaskTemplate.id == template_id).with_for_update())
    if not item:
        raise HTTPException(status_code=404, detail="Шаблон не найден")
    item.title = payload.title.strip()
    item.description = payload.description.strip()
    item.due_offset_days = payload.due_offset_days
    item.recurrence_days = payload.recurrence_days
    item.active = payload.active
    item.version += 1
    item.updated_at = _utcnow()
    _audit(session, admin, "task_template.version", "task_template", str(item.id), {"version": item.version})
    await session.commit()
    return {"id": str(item.id), "version": item.version}


@router.post("/programs/{program_id}/tasks", status_code=201)
async def create_program_task(program_id: uuid.UUID, payload: TaskPayload, request: Request,
                              admin: AdminUser = Depends(require_admin_csrf), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    program = await session.get(Program, program_id)
    today = _utcnow().astimezone(_zone(request.app.state.settings.clinic_timezone)).date()
    if not program or program.status != "active" or (program.ends_on is not None and program.ends_on < today):
        raise HTTPException(status_code=404, detail="Активная программа не найдена")
    if payload.due_at.tzinfo is None:
        raise HTTPException(status_code=400, detail="Срок задачи должен содержать часовой пояс")
    task = TaskInstance(id=uuid.uuid4(), program_id=program.id, title=payload.title.strip(), description=payload.description.strip(), due_at=payload.due_at.astimezone(timezone.utc), status="pending")
    session.add(task)
    await _enqueue_task_reminder(session, task, suffix="24h")
    _audit(session, admin, "task.create", "task", "new", {"program_id": str(program.id), "due_at": task.due_at.isoformat()})
    await session.commit()
    return {"id": str(task.id), "status": task.status}


@router.get("/programs/{program_id}/check-ins")
async def program_checkins(program_id: uuid.UUID, admin: AdminUser = Depends(current_admin), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    rows = (await session.scalars(select(CheckIn).where(CheckIn.program_id == program_id).order_by(CheckIn.week_number))).all()
    return {"check_ins": [{"id": str(row.id), "week_number": row.week_number, "completion_status": row.completion_status, "obstacle_type": row.obstacle_type,
                           "needs_discussion": row.needs_discussion, "needs_materials": row.needs_materials, "created_at": row.created_at.isoformat()} for row in rows]}


@router.get("/programs/{program_id}/tasks")
async def program_tasks(program_id: uuid.UUID, admin: AdminUser = Depends(current_admin), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    program = await session.get(Program, program_id)
    if program is None:
        raise HTTPException(status_code=404, detail="Период сопровождения не найден")
    rows = (await session.scalars(select(TaskInstance).where(TaskInstance.program_id == program.id).order_by(TaskInstance.due_at))).all()
    return {"tasks": [{"id": str(task.id), "title": task.title, "description": task.description, "due_at": task.due_at.isoformat(), "status": task.status} for task in rows]}


@router.patch("/tasks/{task_id}")
async def update_program_task(task_id: uuid.UUID, payload: TaskAdminUpdatePayload, request: Request,
                              admin: AdminUser = Depends(require_admin_csrf), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    values = payload.model_dump(exclude_unset=True)
    if not values:
        raise HTTPException(status_code=400, detail="Укажите данные для изменения задачи")
    task = await session.scalar(select(TaskInstance).where(TaskInstance.id == task_id).with_for_update())
    if task is None:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    program = await session.get(Program, task.program_id)
    today = _utcnow().astimezone(_zone(request.app.state.settings.clinic_timezone)).date()
    if program is None or program.status != "active" or (program.ends_on is not None and program.ends_on < today):
        raise HTTPException(status_code=409, detail="Задача относится к завершённому сопровождению")
    before = {"title": task.title, "due_at": task.due_at.isoformat(), "status": task.status}
    changed_status = False
    if "title" in values and values["title"] is not None:
        task.title = values["title"].strip()
    if "description" in values and values["description"] is not None:
        task.description = values["description"].strip()
    changed_schedule_or_status = "due_at" in values or "status" in values
    if "due_at" in values and values["due_at"] is not None:
        due_at = values["due_at"]
        if due_at.tzinfo is None:
            raise HTTPException(status_code=400, detail="Срок задачи должен содержать часовой пояс")
        task.due_at = due_at.astimezone(timezone.utc)
    if "status" in values and values["status"] is not None:
        task.status = values["status"]
        changed_status = task.status != before["status"]
    if changed_schedule_or_status:
        await session.execute(update(BackgroundJob).where(
            BackgroundJob.status.in_(("pending", "retry")),
            BackgroundJob.job_type == "task_reminder",
            BackgroundJob.payload["task_id"].astext == str(task.id),
        ).values(status="canceled", updated_at=_utcnow()))
        await _enqueue_task_reminder(session, task, suffix=f"admin:{uuid.uuid4()}")
    task.updated_at = _utcnow()
    if changed_status:
        session.add(TaskEvent(task_instance_id=task.id, actor_admin_id=admin.id, status=task.status))
    _audit(session, admin, "task.update", "task", str(task.id), {"before": before, "after": {"title": task.title, "due_at": task.due_at.isoformat(), "status": task.status}})
    await session.commit()
    return {"id": str(task.id), "title": task.title, "description": task.description, "due_at": task.due_at.isoformat(), "status": task.status}


@router.get("/materials")
async def admin_materials(admin: AdminUser = Depends(current_admin), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    rows = (await session.scalars(select(Resource).order_by(Resource.created_at.desc()))).all()
    return {"materials": [{"id": str(row.id), "title": row.title, "type": row.resource_type, "content": row.content, "private_storage_key": row.private_storage_key, "published": row.published, "version": row.version} for row in rows]}


@router.post("/materials", status_code=201)
async def create_material(payload: ResourcePayload, admin: AdminUser = Depends(require_admin_csrf), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    if payload.resource_type == "pdf" and payload.published and not payload.private_storage_key:
        raise HTTPException(status_code=400, detail="Сначала загрузите PDF, затем публикуйте материал")
    item = Resource(title=payload.title.strip(), resource_type=payload.resource_type, content=payload.content.strip(), private_storage_key=payload.private_storage_key, published=payload.published)
    session.add(item)
    _audit(session, admin, "material.create", "resource", "new", {"type": item.resource_type, "published": item.published})
    await session.commit()
    return {"id": str(item.id), "version": item.version}


@router.put("/materials/{resource_id}/file")
async def upload_material_file(resource_id: uuid.UUID, request: Request, admin: AdminUser = Depends(require_admin_csrf),
                               publish: bool | None = Query(default=None),
                               session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    item = await session.scalar(select(Resource).where(Resource.id == resource_id, Resource.resource_type == "pdf").with_for_update())
    if item is None:
        raise HTTPException(status_code=404, detail="PDF-материал не найден")
    if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/pdf":
        raise HTTPException(status_code=415, detail="Ожидается файл PDF")
    chunks: list[bytes] = []
    total = 0
    async for chunk in request.stream():
        total += len(chunk)
        if total > 15 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="PDF не должен превышать 15 МБ")
        chunks.append(chunk)
    data = b"".join(chunks)
    if len(data) < 8 or len(data) > 15 * 1024 * 1024 or not data.startswith(b"%PDF-"):
        raise HTTPException(status_code=400, detail="PDF пустой, слишком большой или имеет неверный формат")
    root = request.app.state.settings.private_materials_dir.resolve()
    root.mkdir(parents=True, exist_ok=True)
    name = f"{uuid.uuid4()}.pdf"
    target = root / name
    temporary = root / f".{name}.tmp"
    temporary.write_bytes(data)
    temporary.replace(target)
    previous = item.private_storage_key
    item.private_storage_key = name
    if publish is not None:
        item.published = publish
    item.version += 1
    item.updated_at = _utcnow()
    _audit(session, admin, "material.file.upload", "resource", str(item.id), {"version": item.version, "replaced": bool(previous)})
    await session.commit()
    return {"id": str(item.id), "version": item.version, "uploaded": True}


@router.put("/materials/{resource_id}")
async def update_material(resource_id: uuid.UUID, payload: ResourcePayload, admin: AdminUser = Depends(require_admin_csrf), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    item = await session.scalar(select(Resource).where(Resource.id == resource_id).with_for_update())
    if not item:
        raise HTTPException(status_code=404, detail="Материал не найден")
    if payload.resource_type == "pdf" and payload.published and not payload.private_storage_key:
        raise HTTPException(status_code=400, detail="Сначала загрузите PDF, затем публикуйте материал")
    item.title = payload.title.strip()
    item.resource_type = payload.resource_type
    item.content = payload.content.strip()
    item.private_storage_key = payload.private_storage_key
    item.published = payload.published
    item.version += 1
    item.updated_at = _utcnow()
    _audit(session, admin, "material.version", "resource", str(item.id), {"version": item.version, "published": item.published})
    await session.commit()
    return {"id": str(item.id), "version": item.version, "published": item.published}


@router.post("/materials/{resource_id}/assign/{client_id}", status_code=201)
async def assign_material(resource_id: uuid.UUID, client_id: int, admin: AdminUser = Depends(require_admin_csrf), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    resource = await session.get(Resource, resource_id)
    user = await session.get(User, client_id)
    if not resource or not user:
        raise HTTPException(status_code=404, detail="Материал или клиент не найден")
    existing = await session.scalar(select(ResourceAssignment).where(ResourceAssignment.resource_id == resource_id, ResourceAssignment.client_id == client_id, ResourceAssignment.order_id.is_(None)))
    if existing:
        return {"id": str(existing.id), "reused": True}
    assignment = ResourceAssignment(resource_id=resource_id, client_id=client_id)
    session.add(assignment)
    _audit(session, admin, "material.assign", "resource_assignment", "new", {"resource_id": str(resource_id), "client_id": client_id})
    await session.commit()
    return {"id": str(assignment.id), "reused": False}


@router.get("/payments")
async def payments(status: str | None = Query(default=None, max_length=40), q: str = Query(default="", max_length=120),
                   limit: int = Query(default=100, ge=1, le=500), admin: AdminUser = Depends(current_admin), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    query = select(PaymentAttempt, Order).join(Order, Order.id == PaymentAttempt.order_id)
    if status:
        query = query.where(PaymentAttempt.status == status)
    if q.strip():
        term = q.strip()
        try:
            identity = uuid.UUID(term)
            query = query.where(or_(PaymentAttempt.id == identity, Order.id == identity))
        except ValueError:
            query = query.join(User, User.id == Order.client_id, isouter=True).where(or_(
                PaymentAttempt.provider_payment_id.ilike(f"%{term}%"),
                User.username.ilike(f"%{term}%"), User.first_name.ilike(f"%{term}%"), User.last_name.ilike(f"%{term}%"),
                Order.client_id == int(term) if term.isdigit() else text("false"),
            ))
    rows = (await session.execute(query.order_by(PaymentAttempt.created_at.desc()).limit(limit))).all()
    return {"payments": [{"id": str(payment.id), "order": _order_data(order), "provider_payment_id": payment.provider_payment_id, "status": payment.status,
                          "amount_cents": payment.amount_cents, "currency": payment.currency, "created_at": payment.created_at.isoformat()} for payment, order in rows]}


@router.get("/refunds")
async def list_refunds(status: str | None = Query(default=None, max_length=40), limit: int = Query(default=100, ge=1, le=500),
                       admin: AdminUser = Depends(current_admin), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    query = select(Refund)
    if status:
        query = query.where(Refund.status == status)
    rows = (await session.scalars(query.order_by(Refund.created_at.desc()).limit(limit))).all()
    return {"refunds": [{"id": str(refund.id), "order_id": str(refund.order_id), "payment_attempt_id": str(refund.payment_attempt_id),
                         "provider_refund_id": refund.provider_refund_id, "status": refund.status, "amount_cents": refund.amount_cents,
                         "currency": refund.currency, "created_at": refund.created_at.isoformat()} for refund in rows]}


@router.post("/payments/{attempt_id}/reconcile")
async def reconcile_payment(attempt_id: uuid.UUID, request: Request, admin: AdminUser = Depends(require_admin_csrf), session: AsyncSession = Depends(get_session)) -> dict[str, str]:
    _owner(admin)
    attempt = await session.get(PaymentAttempt, attempt_id)
    if not attempt or not attempt.provider_payment_id:
        raise HTTPException(status_code=404, detail="Попытка оплаты не найдена")
    from miniapp.payments import verify_and_apply_payment

    status = await verify_and_apply_payment(request.app.state.settings, session, attempt.id, "admin.reconciliation")
    _audit(session, admin, "payment.reconcile", "payment_attempt", str(attempt.id), {"status": status})
    await session.commit()
    return {"status": status}


@router.post("/orders/{order_id}/refunds", status_code=201)
async def create_refund(order_id: uuid.UUID, payload: RefundPayload, request: Request, admin: AdminUser = Depends(require_admin_csrf), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    await session.commit()
    try:
        async with session.begin():
            order = await session.scalar(select(Order).where(Order.id == order_id).with_for_update())
            if not order or order.payment_state not in {"paid", "partial_refund"}:
                raise HTTPException(status_code=409, detail="Заказ не оплачен или уже полностью возвращён")
            attempt = await session.scalar(select(PaymentAttempt).where(PaymentAttempt.order_id == order.id, PaymentAttempt.status == "succeeded").order_by(PaymentAttempt.created_at.desc()).limit(1))
            if not attempt or not attempt.provider_payment_id:
                raise HTTPException(status_code=409, detail="Подтверждённый платёж не найден")
            refunded = await session.scalar(select(func.coalesce(func.sum(Refund.amount_cents), 0)).where(Refund.order_id == order.id, Refund.status.in_(("creating", "pending", "reconciliation", "succeeded"))))
            if payload.amount_cents + int(refunded or 0) > order.amount_cents:
                raise HTTPException(status_code=400, detail="Сумма возвратов превышает оплату")
            refund = Refund(order_id=order.id, payment_attempt_id=attempt.id, idempotence_key=uuid.uuid4(), amount_cents=payload.amount_cents,
                            currency=order.currency, status="creating", created_by_admin_id=admin.id)
            session.add(refund)
            await session.flush()
            refund_id, key, payment_id, currency = refund.id, refund.idempotence_key, attempt.provider_payment_id, order.currency
            await enqueue_job(session, job_type="refund_reconcile", payload={"refund_id": str(refund.id)}, run_at=_utcnow() + timedelta(minutes=2),
                              idempotency_key=f"refund-reconcile:{refund.id}:initial")
    except IntegrityError as error:
        await session.rollback()
        raise HTTPException(status_code=409, detail="Возврат уже создан") from error
    settings = request.app.state.settings
    try:
        provider = YooKassaClient(settings)
        result = await provider.create_refund(payment_id=payment_id, amount_cents=payload.amount_cents, order_id=order_id, idempotence_key=key)
        if _amount_cents(result.get("amount", {}).get("value")) != payload.amount_cents or result.get("amount", {}).get("currency") != currency:
            raise YooKassaError("Сумма возврата провайдера не совпадает")
        provider_refund_id = result.get("id")
        if not provider_refund_id:
            raise YooKassaError("ЮKassa не вернула идентификатор возврата")
    except (YooKassaError, ValueError) as error:
        async with session.begin():
            refund = await session.scalar(select(Refund).where(Refund.id == refund_id).with_for_update())
            if refund:
                refund.status = "reconciliation"
                await enqueue_job(session, job_type="refund_reconcile", payload={"refund_id": str(refund.id)}, run_at=_utcnow() + timedelta(minutes=1),
                                  idempotency_key=f"refund-reconcile:{refund.id}:1")
                _audit(session, admin, "payment.refund.reconciliation", "refund", str(refund.id), {"error": type(error).__name__})
        raise HTTPException(status_code=503, detail="Состояние возврата будет сверено повторно") from error
    async with session.begin():
        refund = await session.scalar(select(Refund).where(Refund.id == refund_id).with_for_update())
        if refund is None:
            raise HTTPException(status_code=404, detail="Возврат не найден")
        refund.provider_refund_id = str(provider_refund_id)
        refund.status = "reconciliation"
        refund.updated_at = _utcnow()
        _audit(session, admin, "payment.refund.create", "refund", str(refund.id), {"status": "reconciliation", "amount_cents": refund.amount_cents})
    from miniapp.payments import verify_and_apply_refund

    try:
        status = await verify_and_apply_refund(request.app.state.settings, session, refund_id, "admin.refund.create")
    except HTTPException:
        async with session.begin():
            await enqueue_job(session, job_type="refund_reconcile", payload={"refund_id": str(refund_id)}, run_at=_utcnow() + timedelta(minutes=2),
                              idempotency_key=f"refund-reconcile:{refund_id}:2")
        raise
    refund = await session.get(Refund, refund_id)
    status = refund.status if refund else status
    return {"id": str(refund_id), "provider_refund_id": str(provider_refund_id), "status": status}


@router.get("/documents")
async def admin_documents(admin: AdminUser = Depends(current_admin), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    rows = (await session.scalars(select(ConsentVersion).order_by(ConsentVersion.document_key, ConsentVersion.created_at.desc()))).all()
    return {"documents": [{"id": row.id, "key": row.document_key, "version": row.version, "title": row.title, "url": row.url, "published": row.published} for row in rows]}


@router.post("/documents", status_code=201)
async def create_document(payload: DocumentPayload, admin: AdminUser = Depends(require_admin_csrf), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    if not payload.url.startswith("https://"):
        raise HTTPException(status_code=400, detail="Документ должен быть доступен по HTTPS")
    if payload.published:
        await session.execute(ConsentVersion.__table__.update().where(ConsentVersion.document_key == payload.document_key).values(published=False))
    item = ConsentVersion(document_key=payload.document_key, version=payload.version, title=payload.title, url=payload.url, published=payload.published)
    session.add(item)
    _audit(session, admin, "consent.version.create", "consent_version", "new", {"key": payload.document_key, "version": payload.version, "published": payload.published})
    try:
        await session.commit()
    except IntegrityError as error:
        await session.rollback()
        raise HTTPException(status_code=409, detail="Такая версия документа уже существует") from error
    return {"id": item.id, "key": item.document_key, "version": item.version}


@router.get("/audit-log")
async def audit_log(limit: int = Query(default=100, ge=1, le=500), admin: AdminUser = Depends(current_admin), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    rows = (await session.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit))).all()
    return {"events": [{"id": row.id, "admin_id": row.admin_id, "action": row.action, "object_type": row.object_type, "object_id": row.object_id,
                        "detail": row.before_after, "created_at": row.created_at.isoformat()} for row in rows]}


@router.get("/financials")
async def financials(start: date, end: date, admin: AdminUser = Depends(current_admin), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    _owner(admin)
    if end < start or (end - start).days > 366:
        raise HTTPException(status_code=400, detail="Диапазон должен быть не больше года")
    start_at = datetime.combine(start, time.min, tzinfo=timezone.utc)
    end_at = datetime.combine(end + timedelta(days=1), time.min, tzinfo=timezone.utc)
    payment_window = func.coalesce(PaymentEvent.occurred_at, PaymentEvent.received_at)
    successful_events = (PaymentEvent.provider_status == "succeeded",
                         payment_window >= start_at, payment_window < end_at)
    receipts = await session.scalar(select(func.coalesce(func.sum(PaymentEvent.amount_cents), 0)).where(*successful_events))
    refunds = await session.scalar(select(func.coalesce(func.sum(Refund.amount_cents), 0)).where(Refund.status == "succeeded", Refund.updated_at >= start_at, Refund.updated_at < end_at))
    request_count = int(await session.scalar(select(func.count(Order.id)).where(Order.created_at >= start_at, Order.created_at < end_at)) or 0)
    paid_order_count = int(await session.scalar(select(func.count(func.distinct(Order.id))).select_from(Order)
        .join(PaymentAttempt, PaymentAttempt.order_id == Order.id).join(PaymentEvent, PaymentEvent.payment_attempt_id == PaymentAttempt.id)
        .where(*successful_events)) or 0)
    cohort_orders = (await session.scalars(select(Order).where(Order.created_at >= start_at, Order.created_at < end_at))).all()
    cohort_paid = sum(order.payment_state in {"paid", "partial_refund", "refunded"} for order in cohort_orders)
    consultation_count = int(await session.scalar(select(func.count(Consultation.id)).join(
        BookingReservation, BookingReservation.id == Consultation.reservation_id,
    ).where(BookingReservation.starts_at >= start_at, BookingReservation.starts_at < end_at)) or 0)
    active_program_count = int(await session.scalar(select(func.count(Program.id)).where(
        Program.status == "active", Program.starts_on <= end, Program.ends_on >= start,
    )) or 0)
    completed_program_count = int(await session.scalar(select(func.count(Program.id)).where(
        Program.status == "completed", Program.updated_at >= start_at, Program.updated_at < end_at,
    )) or 0)
    prior_program = aliased(Program)
    renewal_exists = select(prior_program.id).where(
        prior_program.client_id == Program.client_id,
        prior_program.created_at < Program.created_at,
    ).exists()
    renewal_count = int(await session.scalar(select(func.count(Program.id)).where(
        Program.client_id.is_not(None), Program.created_at >= start_at, Program.created_at < end_at, renewal_exists,
    )) or 0)
    attribution_source = func.coalesce(Order.source_attribution, User.first_source, Order.source, "unknown")
    attribution_rows = (await session.execute(select(
        attribution_source,
        func.count(func.distinct(Order.id)), func.coalesce(func.sum(Order.amount_cents), 0),
    ).join(User, User.id == Order.client_id, isouter=True).where(
        Order.created_at >= start_at, Order.created_at < end_at,
    ).group_by(attribution_source).order_by(func.count(Order.id).desc()))).all()
    service_rows = (await session.execute(select(
        Service.service_type, func.coalesce(func.sum(PaymentEvent.amount_cents), 0),
    ).select_from(PaymentEvent).join(PaymentAttempt, PaymentAttempt.id == PaymentEvent.payment_attempt_id)
      .join(Order, Order.id == PaymentAttempt.order_id).join(Service, Service.id == Order.service_id)
      .where(*successful_events).group_by(Service.service_type))).all()
    return {"from": start.isoformat(), "to": end.isoformat(),
            "confirmed_receipts_cents": int(receipts or 0), "confirmed_refunds_cents": int(refunds or 0),
            "cash_flow_cents": int(receipts or 0) - int(refunds or 0), "requests": request_count,
            "paid_orders": paid_order_count, "consultations": consultation_count,
            "active_programs": active_program_count, "completed_programs": completed_program_count,
            "renewals": renewal_count, "conversion_percent": round(cohort_paid * 100 / len(cohort_orders), 2) if cohort_orders else 0,
            "service_receipts": [{"service_type": kind, "amount_cents": int(amount or 0)} for kind, amount in service_rows],
            "attribution": [{"source": source, "orders": int(count), "amount_cents": int(amount or 0)} for source, count, amount in attribution_rows]}


@router.get("/orders/export.csv")
async def export_orders(start: date, end: date, admin: AdminUser = Depends(current_admin), session: AsyncSession = Depends(get_session)):
    _owner(admin)
    if end < start or (end - start).days > 366:
        raise HTTPException(status_code=400, detail="Диапазон должен быть не больше года")
    rows = (await session.scalars(select(Order).where(Order.created_at >= datetime.combine(start, time.min, tzinfo=timezone.utc), Order.created_at < datetime.combine(end + timedelta(days=1), time.min, tzinfo=timezone.utc)).order_by(Order.created_at))).all()
    refund_totals = dict((await session.execute(select(Refund.order_id, func.sum(Refund.amount_cents)).where(
        Refund.status == "succeeded", Refund.order_id.in_([order.id for order in rows]),
    ).group_by(Refund.order_id))).all()) if rows else {}
    import csv
    import io
    from fastapi.responses import StreamingResponse

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["created_at", "order_id", "client_id", "service_id", "request_status", "payment_status", "service_status", "amount_cents", "refunded_cents", "currency", "source", "source_attribution"])
    for order in rows:
        writer.writerow([order.created_at.isoformat(), str(order.id), order.client_id, order.service_id, order.request_status, order.payment_state, order.service_state, order.amount_cents, int(refund_totals.get(order.id) or 0), order.currency, order.source, order.source_attribution or ""])
    _audit(session, admin, "orders.export", "orders", f"{start.isoformat()}:{end.isoformat()}")
    await session.commit()
    return StreamingResponse(iter([output.getvalue()]), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": "attachment; filename=orders.csv"})
