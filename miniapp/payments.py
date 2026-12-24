from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from miniapp.auth import current_client
from miniapp.config import CoreSettings
from miniapp.db import get_session
from miniapp.jobs import enqueue_job
from miniapp.models import (
    AccessGrant,
    AppSetting,
    BackgroundJob,
    AvailabilitySlot,
    BookingReservation,
    Consultation,
    ConsultationHistory,
    Order,
    PaymentAttempt,
    PaymentEvent,
    Program,
    Refund,
    RefundEvent,
    Service,
    ServiceVersion,
    TaskInstance,
    User,
)


router = APIRouter(tags=["payments"])
WEBHOOK_PATH = "/api/payments/yookassa/webhook"


class YooKassaError(RuntimeError):
    pass


class YooKassaClient:
    def __init__(self, settings: CoreSettings, transport: httpx.AsyncBaseTransport | None = None):
        if not settings.yookassa_shop_id or not settings.yookassa_secret_key:
            raise YooKassaError("Платёжный провайдер не настроен")
        self.settings = settings
        self.transport = transport

    async def _request(self, method: str, path: str, *, payload: dict | None = None, idempotence_key: uuid.UUID | None = None) -> dict:
        headers = {}
        if idempotence_key is not None:
            headers["Idempotence-Key"] = str(idempotence_key)
        timeout = httpx.Timeout(12.0, connect=4.0)
        async with httpx.AsyncClient(
            base_url=self.settings.yookassa_api_url,
            auth=(self.settings.yookassa_shop_id, self.settings.yookassa_secret_key),
            timeout=timeout,
            transport=self.transport,
        ) as client:
            try:
                response = await client.request(method, path, json=payload, headers=headers)
            except httpx.HTTPError as error:
                raise YooKassaError("Платёжный провайдер временно недоступен") from error
        if response.status_code < 200 or response.status_code >= 300:
            raise YooKassaError(f"Платёжный провайдер вернул HTTP {response.status_code}")
        try:
            result = response.json()
        except ValueError as error:
            raise YooKassaError("Платёжный провайдер вернул некорректный ответ") from error
        if not isinstance(result, dict):
            raise YooKassaError("Платёжный провайдер вернул некорректный ответ")
        return result

    async def create_payment(self, *, order: Order, title: str, return_url: str, idempotence_key: uuid.UUID) -> dict:
        amount = Decimal(order.amount_cents) / Decimal(100)
        payload = {
            "amount": {"value": f"{amount:.2f}", "currency": order.currency},
            "capture": True,
            "confirmation": {"type": "redirect", "return_url": return_url},
            "description": title[:128],
            "metadata": {"order_id": str(order.id)},
        }
        return await self._request("POST", "/payments", payload=payload, idempotence_key=idempotence_key)

    async def get_payment(self, payment_id: str) -> dict:
        return await self._request("GET", f"/payments/{payment_id}")

    async def create_refund(self, *, payment_id: str, amount_cents: int, order_id: uuid.UUID, idempotence_key: uuid.UUID) -> dict:
        value = Decimal(amount_cents) / Decimal(100)
        return await self._request(
            "POST",
            "/refunds",
            payload={
                "payment_id": payment_id,
                "amount": {"value": f"{value:.2f}", "currency": "RUB"},
                "metadata": {"order_id": str(order_id)},
            },
            idempotence_key=idempotence_key,
        )

    async def get_refund(self, refund_id: str) -> dict:
        return await self._request("GET", f"/refunds/{refund_id}")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _amount_cents(value: object) -> int:
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError) as error:
        raise ValueError("Некорректная сумма платежа") from error
    cents = amount * 100
    if amount < 0 or cents != cents.to_integral_value():
        raise ValueError("Некорректная сумма платежа")
    return int(cents)


def _payment_state(provider_status: str) -> str:
    if provider_status in {"pending", "waiting_for_capture"}:
        return provider_status
    if provider_status == "succeeded":
        return "succeeded"
    if provider_status == "canceled":
        return "canceled"
    return "reconciliation"


def _format_amount(cents: int) -> str:
    return f"{cents // 100}.{cents % 100:02d}"


def _attempt_payload(attempt: PaymentAttempt) -> dict[str, object]:
    return {
        "id": str(attempt.id),
        "status": attempt.status,
        "confirmation_url": attempt.confirmation_url,
        "provider_payment_id": attempt.provider_payment_id,
        "amount_cents": attempt.amount_cents,
        "currency": attempt.currency,
    }


async def _queue_reconciliation(session: AsyncSession, attempt: PaymentAttempt, run_at: datetime) -> None:
    await enqueue_job(
        session,
        job_type="payment_reconcile",
        payload={"payment_attempt_id": str(attempt.id)},
        run_at=run_at,
        idempotency_key=f"payment-reconcile:{attempt.id}:{int(run_at.timestamp() // 300)}",
    )


async def _queue_refund_reconciliation(session: AsyncSession, refund: Refund, run_at: datetime) -> None:
    await enqueue_job(
        session,
        job_type="refund_reconcile",
        payload={"refund_id": str(refund.id)},
        run_at=run_at,
        idempotency_key=f"refund-reconcile:{refund.id}:{int(run_at.timestamp() // 300)}",
    )


def _return_url(settings: CoreSettings, order_id: uuid.UUID) -> str:
    base = settings.miniapp_url.strip().rstrip("/")
    if not base or (settings.app_env == "production" and not base.startswith("https://")):
        raise HTTPException(status_code=503, detail="Адрес возврата оплаты не настроен")
    return base + "/?" + urlencode({"payment": "return", "order_id": str(order_id)})


@router.post("/api/miniapp/orders/{order_id}/payments", status_code=201)
async def create_payment(
    order_id: uuid.UUID,
    request: Request,
    response: Response,
    user: User = Depends(current_client),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    settings: CoreSettings = request.app.state.settings
    if not settings.yookassa_shop_id or not settings.yookassa_secret_key or not settings.miniapp_url:
        raise HTTPException(status_code=503, detail="Оплата временно недоступна")
    return_url = _return_url(settings, order_id)
    await session.commit()
    manual_review = False
    try:
        async with session.begin():
            order = await session.scalar(
                select(Order).where(Order.id == order_id, Order.client_id == user.id).with_for_update()
            )
            if order is None:
                raise HTTPException(status_code=404, detail="Заказ не найден")
            if order.payment_state != "unpaid":
                raise HTTPException(status_code=409, detail="Этот заказ уже оплачен или возвращён")
            attempt = await session.scalar(
                select(PaymentAttempt)
                .where(PaymentAttempt.order_id == order.id)
                .order_by(PaymentAttempt.created_at.desc())
                .limit(1)
                .with_for_update()
            )
            previous_attempt_canceled = attempt is not None and attempt.status == "canceled"
            if attempt and attempt.provider_payment_id and attempt.status in {"pending", "waiting_for_capture", "succeeded", "reconciliation"}:
                response.status_code = 200
                return _attempt_payload(attempt)
            if attempt and attempt.status in {"creating", "reconciliation"} and not attempt.provider_payment_id:
                created_at = getattr(attempt, "created_at", None) or _utcnow()
                if created_at <= _utcnow() - timedelta(hours=24):
                    attempt.status = "reconciliation"
                    attempt.next_reconcile_at = None
                    await enqueue_job(
                        session, job_type="admin_payment_review",
                        payload={"order_id": str(order.id), "payment_attempt_id": str(attempt.id)},
                        run_at=_utcnow(), idempotency_key=f"payment-manual-review:{attempt.id}",
                    )
                    manual_review = True
                else:
                    attempt.status = "creating"
            else:
                attempt = PaymentAttempt(
                    id=uuid.uuid4(),
                    order_id=order.id,
                    idempotence_key=uuid.uuid4(),
                    status="creating",
                    amount_cents=order.amount_cents,
                    currency=order.currency,
                    created_at=_utcnow(),
                )
                session.add(attempt)
            reservation = await session.scalar(select(BookingReservation).where(BookingReservation.order_id == order.id).with_for_update())
            service = await session.scalar(select(Service).where(Service.id == order.service_id))
            retry_after_cancel = previous_attempt_canceled
            if reservation is not None and reservation.status != "reserved":
                if not (reservation.status == "released" and retry_after_cancel and reservation.slot_id is not None):
                    raise HTTPException(status_code=409, detail="Резерв времени истёк. Выберите свободное время и оформите новый заказ")
                slot = await session.scalar(select(AvailabilitySlot).where(AvailabilitySlot.id == reservation.slot_id).with_for_update())
                if slot is None or slot.status != "free" or slot.starts_at <= _utcnow():
                    raise HTTPException(status_code=409, detail="Время записи уже недоступно. Выберите другой слот")
                conflict = await session.scalar(select(BookingReservation.id).where(
                    BookingReservation.id != reservation.id,
                    BookingReservation.specialist_id == slot.specialist_id,
                    or_(BookingReservation.status == "booked", and_(BookingReservation.status == "reserved", BookingReservation.expires_at > _utcnow())),
                    BookingReservation.starts_at < slot.ends_at,
                    BookingReservation.ends_at > slot.starts_at,
                ).limit(1))
                if conflict is not None:
                    raise HTTPException(status_code=409, detail="Это время уже занято. Выберите другой слот")
                ttl_setting = await session.get(AppSetting, "booking.reservation_ttl_seconds")
                ttl_seconds = settings.reservation_ttl_seconds
                if ttl_setting is not None:
                    ttl_seconds = int(ttl_setting.setting_value.get("value", ttl_seconds))
                reservation.status = "reserved"
                reservation.expires_at = _utcnow() + timedelta(seconds=ttl_seconds)
                reservation.updated_at = _utcnow()
                await enqueue_job(
                    session, job_type="reservation_expire", payload={"reservation_id": str(reservation.id), "order_id": str(order.id)},
                    run_at=reservation.expires_at, idempotency_key=f"reservation-expire:{reservation.id}:retry:{attempt.id}",
                )
            if manual_review:
                attempt_id = attempt.id
                idempotence_key = attempt.idempotence_key
                title = ""
                amount_cents = order.amount_cents
                currency = order.currency
                order_for_provider = order
            else:
                version = await session.scalar(
                    select(ServiceVersion).where(ServiceVersion.service_id == order.service_id, ServiceVersion.version == order.service_version)
                )
                if service is None or version is None:
                    raise HTTPException(status_code=409, detail="Условия заказа недоступны")
                await session.flush()
                attempt_id = attempt.id
                idempotence_key = attempt.idempotence_key
                title = version.title
                amount_cents = order.amount_cents
                currency = order.currency
                order_for_provider = order
                await _queue_reconciliation(session, attempt, _utcnow() + timedelta(minutes=1))
        # The provider request is outside a database transaction; repeating it uses the same idempotence key.
    except IntegrityError as error:
        await session.rollback()
        raise HTTPException(status_code=409, detail="Платёж уже создаётся. Обновите состояние заказа") from error

    if manual_review:
        raise HTTPException(status_code=409, detail="Платёж требует сверки администратором")
    try:
        provider = YooKassaClient(settings)
        payment = await provider.create_payment(
            order=order_for_provider,
            title=title,
            return_url=return_url,
            idempotence_key=idempotence_key,
        )
        if payment.get("metadata", {}).get("order_id") != str(order_id):
            raise YooKassaError("Платёж не связан с заказом")
        if _amount_cents(payment.get("amount", {}).get("value")) != amount_cents or payment.get("amount", {}).get("currency") != currency:
            raise YooKassaError("Сумма платежа не совпадает с заказом")
        confirmation = payment.get("confirmation") or {}
        confirmation_url = confirmation.get("confirmation_url")
        if confirmation_url is not None and not str(confirmation_url).startswith("https://"):
            raise YooKassaError("Провайдер вернул небезопасный адрес оплаты")
        payment_status = _payment_state(str(payment.get("status", "")))
        if not payment.get("id") or not confirmation_url and payment_status not in {"succeeded", "canceled"}:
            raise YooKassaError("Провайдер не вернул ссылку оплаты")
    except (YooKassaError, ValueError) as error:
        async with session.begin():
            attempt = await session.scalar(select(PaymentAttempt).where(PaymentAttempt.id == attempt_id).with_for_update())
            if attempt:
                attempt.status = "reconciliation"
                attempt.next_reconcile_at = _utcnow() + timedelta(seconds=60)
                await _queue_reconciliation(session, attempt, attempt.next_reconcile_at)
        raise HTTPException(status_code=503, detail="Не удалось начать оплату. Состояние будет проверено повторно") from error

    async with session.begin():
        attempt = await session.scalar(select(PaymentAttempt).where(PaymentAttempt.id == attempt_id).with_for_update())
        if attempt is None:
            raise HTTPException(status_code=500, detail="Попытка оплаты не найдена")
        if attempt.provider_payment_id and attempt.provider_payment_id != payment["id"]:
            raise HTTPException(status_code=409, detail="Нарушена связь попытки оплаты")
        attempt.provider_payment_id = str(payment["id"])
        attempt.status = payment_status
        attempt.confirmation_url = confirmation_url
        attempt.updated_at = _utcnow()
        if payment_status in {"pending", "waiting_for_capture", "reconciliation"}:
            attempt.next_reconcile_at = _utcnow() + timedelta(minutes=2)
        result = _attempt_payload(attempt)
    if payment_status in {"succeeded", "canceled"}:
        await verify_and_apply_payment(settings, session, attempt_id, "payment.create_response")
    return result


async def _grant_paid_order(session: AsyncSession, order: Order, attempt: PaymentAttempt) -> None:
    service = await session.scalar(select(Service).where(Service.id == order.service_id))
    if service is None or order.client_id is None:
        raise RuntimeError("Оплаченный заказ не содержит владельца или услуги")
    for grant_type in ("cabinet", service.service_type):
        exists = await session.scalar(
            select(AccessGrant.id).where(AccessGrant.order_id == order.id, AccessGrant.grant_type == grant_type)
        )
        if exists is None:
            session.add(AccessGrant(
                id=uuid.uuid4(),
                order_id=order.id,
                client_id=order.client_id,
                grant_type=grant_type,
                status="active",
            ))

    if service.service_type == "accompaniment":
        existing_program = await session.scalar(select(Program.id).where(Program.order_id == order.id))
        if existing_program is None:
            version = await session.scalar(select(ServiceVersion).where(ServiceVersion.service_id == service.id, ServiceVersion.version == order.service_version))
            session.add(Program(id=uuid.uuid4(), order_id=order.id, client_id=order.client_id, status="awaiting_start", duration_days=version.duration_days if version and version.duration_days else 30))
            order.service_state = "awaiting_start"
        await enqueue_job(
            session,
            job_type="payment_confirmation",
            payload={"order_id": str(order.id), "payment_attempt_id": str(attempt.id)},
            run_at=_utcnow(),
            idempotency_key=f"payment-confirmation:{order.id}",
        )
        return

    reservation = await session.scalar(
        select(BookingReservation).where(BookingReservation.order_id == order.id).order_by(BookingReservation.created_at.desc()).limit(1).with_for_update()
    )
    consultation = await session.scalar(select(Consultation).where(Consultation.order_id == order.id).with_for_update())
    if reservation is not None and reservation.status in {"reserved", "booked"}:
        try:
            async with session.begin_nested():
                reservation.status = "booked"
                reservation.expires_at = None
                if consultation is None:
                    consultation = Consultation(
                        id=uuid.uuid4(), order_id=order.id, reservation_id=reservation.id, client_id=order.client_id,
                        status="scheduled", source="telegram",
                    )
                    session.add(consultation)
                else:
                    consultation.status = "scheduled"
                await session.flush()
            order.service_state = "scheduled"
        except IntegrityError:
            reservation.status = "released"
            reservation.expires_at = None
            order.service_state = "awaiting_booking"
            if consultation is None:
                consultation = Consultation(
                    id=uuid.uuid4(), order_id=order.id, reservation_id=reservation.id, client_id=order.client_id,
                    status="time_review", source="telegram",
                )
                session.add(consultation)
            else:
                consultation.status = "time_review"
            await enqueue_job(
                session,
                job_type="admin_late_payment",
                payload={"order_id": str(order.id), "payment_attempt_id": str(attempt.id)},
                run_at=_utcnow(),
                idempotency_key=f"admin-late-payment:{order.id}",
            )
    else:
        order.service_state = "awaiting_booking"
        if consultation is None:
            session.add(Consultation(id=uuid.uuid4(), order_id=order.id, client_id=order.client_id, status="time_review", source="telegram"))
        await enqueue_job(
            session,
            job_type="admin_late_payment",
            payload={"order_id": str(order.id), "payment_attempt_id": str(attempt.id)},
            run_at=_utcnow(),
            idempotency_key=f"admin-late-payment:{order.id}",
        )

    if reservation is not None and reservation.status == "booked":
        for hours in (24, 1):
            reminder_at = reservation.starts_at - timedelta(hours=hours)
            if reminder_at > _utcnow():
                await enqueue_job(
                    session,
                    job_type="consultation_reminder",
                    payload={"consultation_id": str(consultation.id), "hours_before": hours},
                    run_at=reminder_at,
                    idempotency_key=f"consultation-reminder:{consultation.id}:{hours}",
                )
        if consultation is not None and consultation.status == "scheduled":
            await enqueue_job(
                session,
                job_type="admin_consultation_booked",
                payload={"order_id": str(order.id)},
                run_at=_utcnow(),
                idempotency_key=f"admin-consultation-booked:{order.id}",
            )
    await enqueue_job(
        session,
        job_type="payment_confirmation",
        payload={"order_id": str(order.id), "payment_attempt_id": str(attempt.id)},
        run_at=_utcnow(),
        idempotency_key=f"payment-confirmation:{order.id}",
    )


async def verify_and_apply_payment(settings: CoreSettings, session: AsyncSession, attempt_id: uuid.UUID, event_type: str) -> str:
    attempt = await session.scalar(select(PaymentAttempt).where(PaymentAttempt.id == attempt_id))
    if attempt is None or not attempt.provider_payment_id:
        raise HTTPException(status_code=404, detail="Платёж не найден")
    provider = YooKassaClient(settings)
    try:
        payment = await provider.get_payment(attempt.provider_payment_id)
    except YooKassaError as error:
        await session.commit()
        async with session.begin():
            locked = await session.scalar(select(PaymentAttempt).where(PaymentAttempt.id == attempt_id).with_for_update())
            if locked:
                locked.status = "reconciliation"
                locked.next_reconcile_at = _utcnow() + timedelta(minutes=2)
                await _queue_reconciliation(session, locked, locked.next_reconcile_at)
        raise HTTPException(status_code=503, detail="Статус оплаты проверяется повторно") from error

    try:
        amount_cents = _amount_cents(payment.get("amount", {}).get("value"))
    except ValueError as error:
        raise HTTPException(status_code=400, detail="Некорректная сумма у платёжного провайдера") from error
    if payment.get("id") != attempt.provider_payment_id or payment.get("amount", {}).get("currency") != attempt.currency or amount_cents != attempt.amount_cents:
        raise HTTPException(status_code=400, detail="Платёжные данные не совпадают с заказом")
    metadata = payment.get("metadata") or {}
    if metadata.get("order_id") != str(attempt.order_id):
        raise HTTPException(status_code=400, detail="Платёж не относится к заказу")
    status = _payment_state(str(payment.get("status", "")))

    await session.commit()
    async with session.begin():
        locked_attempt = await session.scalar(select(PaymentAttempt).where(PaymentAttempt.id == attempt_id).with_for_update())
        if locked_attempt is None:
            raise HTTPException(status_code=404, detail="Платёж не найден")
        order = await session.scalar(select(Order).where(Order.id == locked_attempt.order_id).with_for_update())
        if order is None:
            raise HTTPException(status_code=404, detail="Заказ не найден")
        provider_event_id = f"payment:{locked_attempt.provider_payment_id}:{status}"
        event_statement = insert(PaymentEvent).values(
            id=uuid.uuid4(),
            payment_attempt_id=locked_attempt.id,
            provider_event_id=provider_event_id,
            event_type=event_type,
            provider_status=status,
            amount_cents=amount_cents,
            currency=locked_attempt.currency,
            occurred_at=_parse_provider_date(payment.get("updated_at")),
        ).on_conflict_do_nothing(index_elements=[PaymentEvent.provider_event_id]).returning(PaymentEvent.id)
        inserted = (await session.execute(event_statement)).scalar_one_or_none()
        if inserted is None:
            if status in {"pending", "waiting_for_capture", "reconciliation"}:
                locked_attempt.status = status
                locked_attempt.next_reconcile_at = _utcnow() + timedelta(minutes=5)
                await _queue_reconciliation(session, locked_attempt, locked_attempt.next_reconcile_at)
            return locked_attempt.status
        locked_attempt.status = status
        locked_attempt.updated_at = _utcnow()
        if status in {"pending", "waiting_for_capture", "reconciliation"}:
            locked_attempt.next_reconcile_at = _utcnow() + timedelta(minutes=5)
            await _queue_reconciliation(session, locked_attempt, locked_attempt.next_reconcile_at)
        elif status == "canceled":
            locked_attempt.next_reconcile_at = None
            reservation = await session.scalar(select(BookingReservation).where(BookingReservation.order_id == order.id).with_for_update())
            if reservation is not None and reservation.status == "reserved":
                reservation.status = "released"
                reservation.expires_at = None
        elif status == "succeeded":
            order.payment_state = "paid"
            order.updated_at = _utcnow()
            locked_attempt.next_reconcile_at = None
            await _grant_paid_order(session, order, locked_attempt)
    return status


async def verify_and_apply_refund(settings: CoreSettings, session: AsyncSession, refund_id: uuid.UUID, event_type: str) -> str:
    refund = await session.scalar(select(Refund).where(Refund.id == refund_id))
    if refund is None:
        raise HTTPException(status_code=404, detail="Возврат не найден")
    refund_created_at = refund.created_at or _utcnow()
    if not refund.provider_refund_id and refund_created_at <= _utcnow() - timedelta(hours=24):
        await session.commit()
        async with session.begin():
            locked = await session.scalar(select(Refund).where(Refund.id == refund_id).with_for_update())
            if locked:
                locked.status = "reconciliation"
                locked.updated_at = _utcnow()
                await enqueue_job(
                    session, job_type="admin_refund_review",
                    payload={"refund_id": str(locked.id), "order_id": str(locked.order_id)},
                    run_at=_utcnow(), idempotency_key=f"refund-manual-review:{locked.id}",
                )
        return "manual_review"
    provider = YooKassaClient(settings)
    payment_id: str | None = None
    if not refund.provider_refund_id:
        attempt = await session.get(PaymentAttempt, refund.payment_attempt_id)
        if attempt is None or not attempt.provider_payment_id:
            raise HTTPException(status_code=409, detail="Возврат не связан с подтверждённым платежом")
        payment_id = attempt.provider_payment_id
    await session.commit()
    try:
        if refund.provider_refund_id:
            result = await provider.get_refund(refund.provider_refund_id)
        else:
            if payment_id is None:
                raise YooKassaError("Нет исходной попытки оплаты")
            result = await provider.create_refund(payment_id=payment_id, amount_cents=refund.amount_cents,
                                                 order_id=refund.order_id, idempotence_key=refund.idempotence_key)
            if not result.get("id"):
                raise YooKassaError("ЮKassa не вернула идентификатор возврата")
            refund.provider_refund_id = str(result["id"])
            await session.commit()
            result = await provider.get_refund(refund.provider_refund_id)
    except YooKassaError as error:
        await session.commit()
        async with session.begin():
            locked = await session.scalar(select(Refund).where(Refund.id == refund_id).with_for_update())
            if locked:
                locked.status = "reconciliation"
                locked.updated_at = _utcnow()
                await _queue_refund_reconciliation(session, locked, _utcnow() + timedelta(minutes=5))
        raise HTTPException(status_code=503, detail="Статус возврата проверяется повторно") from error
    try:
        amount_cents = _amount_cents(result.get("amount", {}).get("value"))
    except ValueError as error:
        raise HTTPException(status_code=400, detail="Некорректная сумма возврата у провайдера") from error
    if result.get("id") != refund.provider_refund_id or result.get("payment_id") is None or amount_cents != refund.amount_cents or result.get("amount", {}).get("currency") != refund.currency:
        raise HTTPException(status_code=400, detail="Данные возврата не совпадают с заказом")
    status = result.get("status")
    if status not in {"pending", "succeeded", "canceled"}:
        status = "reconciliation"
    await session.commit()
    async with session.begin():
        locked = await session.scalar(select(Refund).where(Refund.id == refund_id).with_for_update())
        if locked is None:
            raise HTTPException(status_code=404, detail="Возврат не найден")
        attempt = await session.get(PaymentAttempt, locked.payment_attempt_id)
        if attempt is None or result.get("payment_id") != attempt.provider_payment_id:
            raise HTTPException(status_code=400, detail="Возврат не связан с платежом заказа")
        order = await session.scalar(select(Order).where(Order.id == locked.order_id).with_for_update())
        if order is None:
            raise HTTPException(status_code=404, detail="Заказ не найден")
        statement = insert(RefundEvent).values(
            id=uuid.uuid4(), refund_id=locked.id, provider_event_id=f"refund:{locked.provider_refund_id}:{status}",
            provider_status=status, amount_cents=amount_cents, currency=locked.currency,
            occurred_at=_parse_provider_date(result.get("created_at")),
        ).on_conflict_do_nothing(index_elements=[RefundEvent.provider_event_id]).returning(RefundEvent.id)
        inserted = (await session.execute(statement)).scalar_one_or_none()
        if inserted is None:
            if locked.status in {"pending", "reconciliation"}:
                await _queue_refund_reconciliation(session, locked, _utcnow() + timedelta(minutes=5))
            return locked.status
        locked.status = status
        locked.updated_at = _utcnow()
        if status == "succeeded":
            total = await session.scalar(select(func.coalesce(func.sum(Refund.amount_cents), 0)).where(Refund.order_id == order.id, Refund.status == "succeeded", Refund.id != locked.id))
            order.payment_state = "refunded" if int(total or 0) + locked.amount_cents >= order.amount_cents else "partial_refund"
            order.updated_at = _utcnow()
            if order.payment_state == "refunded":
                service = await session.get(Service, order.service_id)
                if order.service_state not in {"done", "completed"}:
                    order.service_state = "terminated" if service and service.service_type == "accompaniment" else "canceled"
                await session.execute(AccessGrant.__table__.update().where(AccessGrant.order_id == order.id, AccessGrant.status == "active").values(status="revoked", revoked_at=_utcnow()))
                program = await session.scalar(select(Program).where(Program.order_id == order.id).with_for_update())
                if program is not None:
                    program.status = "terminated"
                    program.updated_at = _utcnow()
                    task_ids = (await session.scalars(select(TaskInstance.id).where(TaskInstance.program_id == program.id))).all()
                    await session.execute(
                        update(BackgroundJob).where(
                            BackgroundJob.status.in_(("pending", "retry")),
                            or_(
                                BackgroundJob.payload["program_id"].astext == str(program.id),
                                BackgroundJob.payload["task_id"].astext.in_([str(item) for item in task_ids]) if task_ids else False,
                            ),
                        ).values(status="canceled", updated_at=_utcnow(), last_error="Отменено после возврата заказа")
                    )
                consultation = await session.scalar(select(Consultation).where(Consultation.order_id == order.id).with_for_update())
                if consultation is not None and consultation.status not in {"done", "no_show", "canceled"}:
                    old_reservation_id = consultation.reservation_id
                    reservation = await session.scalar(select(BookingReservation).where(BookingReservation.id == old_reservation_id).with_for_update()) if old_reservation_id else None
                    if reservation is not None and reservation.status in {"reserved", "booked"}:
                        reservation.status = "released"
                        reservation.expires_at = None
                    consultation.status = "canceled"
                    session.add(ConsultationHistory(
                        consultation_id=consultation.id, action="canceled", old_reservation_id=old_reservation_id,
                        detail={"reason": "order_refunded"},
                    ))
        elif status in {"pending", "reconciliation"}:
            await _queue_refund_reconciliation(session, locked, _utcnow() + timedelta(minutes=5))
    return status


async def reconcile_payment_attempt(settings: CoreSettings, session: AsyncSession, attempt_id: uuid.UUID, event_type: str) -> str:
    attempt = await session.scalar(select(PaymentAttempt).where(PaymentAttempt.id == attempt_id))
    if attempt is None:
        raise HTTPException(status_code=404, detail="Попытка оплаты не найдена")
    if attempt.provider_payment_id:
        return await verify_and_apply_payment(settings, session, attempt.id, event_type)
    order = await session.scalar(select(Order).where(Order.id == attempt.order_id))
    if order is None:
        raise HTTPException(status_code=404, detail="Заказ не найден")
    version = await session.scalar(select(ServiceVersion).where(ServiceVersion.service_id == order.service_id, ServiceVersion.version == order.service_version))
    if version is None:
        raise HTTPException(status_code=409, detail="Условия заказа недоступны")
    if (attempt.created_at or _utcnow()) <= _utcnow() - timedelta(hours=24):
        await session.commit()
        async with session.begin():
            locked = await session.scalar(select(PaymentAttempt).where(PaymentAttempt.id == attempt.id).with_for_update())
            if locked:
                locked.status = "reconciliation"
                locked.next_reconcile_at = None
                await enqueue_job(
                    session, job_type="admin_payment_review",
                    payload={"order_id": str(order.id), "payment_attempt_id": str(locked.id)},
                    run_at=_utcnow(), idempotency_key=f"payment-manual-review:{locked.id}",
                )
        return "manual_review"
    provider = YooKassaClient(settings)
    return_url = _return_url(settings, order.id)
    await session.commit()
    try:
        result = await provider.create_payment(order=order, title=version.title, return_url=return_url, idempotence_key=attempt.idempotence_key)
        if result.get("metadata", {}).get("order_id") != str(order.id):
            raise YooKassaError("Платёж не связан с заказом")
        if _amount_cents(result.get("amount", {}).get("value")) != attempt.amount_cents or result.get("amount", {}).get("currency") != attempt.currency:
            raise YooKassaError("Сумма платежа не совпадает с заказом")
        if not result.get("id"):
            raise YooKassaError("ЮKassa не вернула идентификатор платежа")
    except (YooKassaError, ValueError) as error:
        await session.commit()
        async with session.begin():
            locked = await session.scalar(select(PaymentAttempt).where(PaymentAttempt.id == attempt.id).with_for_update())
            if locked:
                locked.status = "reconciliation"
                locked.next_reconcile_at = _utcnow() + timedelta(minutes=2)
                await _queue_reconciliation(session, locked, locked.next_reconcile_at)
        raise HTTPException(status_code=503, detail="Статус оплаты проверяется повторно") from error
    async with session.begin():
        locked = await session.scalar(select(PaymentAttempt).where(PaymentAttempt.id == attempt.id).with_for_update())
        if locked is None:
            raise HTTPException(status_code=404, detail="Попытка оплаты не найдена")
        if locked.provider_payment_id and locked.provider_payment_id != str(result["id"]):
            raise HTTPException(status_code=409, detail="Нарушена связь попытки оплаты")
        confirmation = result.get("confirmation") or {}
        confirmation_url = confirmation.get("confirmation_url")
        if confirmation_url is not None and not str(confirmation_url).startswith("https://"):
            raise HTTPException(status_code=400, detail="Провайдер вернул небезопасный адрес оплаты")
        locked.provider_payment_id = str(result["id"])
        locked.status = _payment_state(str(result.get("status", "")))
        locked.confirmation_url = confirmation_url
        locked.updated_at = _utcnow()
        if locked.status in {"pending", "waiting_for_capture", "reconciliation"}:
            locked.next_reconcile_at = _utcnow() + timedelta(minutes=2)
            await _queue_reconciliation(session, locked, locked.next_reconcile_at)
        final_status = locked.status
    if final_status in {"succeeded", "canceled"}:
        return await verify_and_apply_payment(settings, session, attempt.id, event_type)
    return final_status


def _parse_provider_date(value: object) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return result if result.tzinfo is not None else result.replace(tzinfo=timezone.utc)


@router.get("/api/miniapp/orders/{order_id}/payments/status")
async def payment_status(order_id: uuid.UUID, request: Request, user: User = Depends(current_client), session: AsyncSession = Depends(get_session)) -> dict[str, object]:
    order = await session.scalar(select(Order).where(Order.id == order_id, Order.client_id == user.id))
    if order is None:
        raise HTTPException(status_code=404, detail="Заказ не найден")
    attempt = await session.scalar(select(PaymentAttempt).where(PaymentAttempt.order_id == order.id).order_by(PaymentAttempt.created_at.desc()).limit(1))
    if attempt is None:
        return {"order_id": str(order.id), "payment_status": order.payment_state, "attempt": None}
    if attempt.status in {"creating", "pending", "waiting_for_capture", "reconciliation"}:
        await reconcile_payment_attempt(request.app.state.settings, session, attempt.id, "payment.status_check")
        await session.refresh(order)
        await session.refresh(attempt)
    return {"order_id": str(order.id), "payment_status": order.payment_state, "attempt": _attempt_payload(attempt)}


@router.post(WEBHOOK_PATH, status_code=200)
async def yookassa_webhook(payload: dict, request: Request, session: AsyncSession = Depends(get_session)) -> dict[str, str]:
    event_type = payload.get("event")
    obj = payload.get("object")
    provider_payment_id = obj.get("id") if isinstance(obj, dict) else None
    if event_type == "refund.succeeded" and isinstance(provider_payment_id, str):
        refund = await session.scalar(select(Refund).where(Refund.provider_refund_id == provider_payment_id))
        if refund is None:
            return {"status": "unknown_refund"}
        status = await verify_and_apply_refund(request.app.state.settings, session, refund.id, event_type)
        return {"status": status}
    if event_type not in {"payment.succeeded", "payment.canceled", "payment.waiting_for_capture"} or not isinstance(provider_payment_id, str):
        return {"status": "ignored"}
    attempt = await session.scalar(select(PaymentAttempt).where(PaymentAttempt.provider_payment_id == provider_payment_id))
    if attempt is None:
        return {"status": "unknown_payment"}
    status = await verify_and_apply_payment(request.app.state.settings, session, attempt.id, event_type)
    return {"status": status}
