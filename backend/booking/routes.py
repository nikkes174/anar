from __future__ import annotations

import sqlite3
from flask import Blueprint, current_app, jsonify, request

from backend.booking.service import available_dates, available_slots, create_appointment, parse_idempotency
from backend.booking.time_utils import parse_date, utc_now
from backend.booking.validators import require_object, validate_patient
from backend.errors import APIError
from backend.rate_limit import consume_rate_limit


booking_api = Blueprint("booking_api", __name__, url_prefix="/api/booking")


def _rate_limit(scope: str, limit: int, window: int) -> None:
    try:
        allowed = consume_rate_limit(
            current_app.config["DATABASE_PATH"],
            scope=scope,
            subject=request.remote_addr or "unknown",
            secret=current_app.config["SECRET_KEY"],
            limit=limit,
            window_seconds=window,
            now=utc_now(),
        )
    except sqlite3.OperationalError as error:
        raise APIError("Сервис временно недоступен. Попробуйте позже", 503) from error
    if not allowed:
        raise APIError("Слишком много запросов. Попробуйте позже", 429)


@booking_api.get("/config")
def booking_config():
    zone_name = current_app.config["CLINIC_TIMEZONE"]
    settings_ok = bool(current_app.config["PRIVACY_POLICY_URL"] and current_app.config["PRIVACY_POLICY_VERSION"])
    from config import Settings

    settings = Settings.load(current_app.config)
    zone = settings.timezone()
    enabled = bool(zone and settings.privacy_policy_is_configured())
    return jsonify({
        "timezone": zone_name if zone else None,
        "booking_enabled": enabled,
        "privacy_policy_url": settings.privacy_policy_url if settings_ok and settings.privacy_policy_is_configured() else None,
        "message": None if enabled else "Онлайн-запись временно недоступна",
    })


@booking_api.get("/availability")
def booking_availability():
    _rate_limit("public-availability", 120, 60)
    from config import Settings

    settings = Settings.load(current_app.config)
    zone = settings.timezone()
    if zone is None:
        raise APIError("Онлайн-запись временно недоступна", 503)
    try:
        start = parse_date(request.args.get("from"))
        end = parse_date(request.args.get("to"))
    except ValueError as error:
        raise APIError(str(error), 400) from error
    if end < start:
        raise APIError("Конечная дата должна быть не раньше начальной", 400)
    if (end - start).days + 1 > 62:
        raise APIError("Диапазон запроса не может превышать 62 дня", 400)
    try:
        days = available_dates(current_app.config["DATABASE_PATH"], start, end, zone)
    except ValueError as error:
        raise APIError(str(error), 400) from error
    except sqlite3.OperationalError as error:
        raise APIError("Расписание временно недоступно", 503) from error
    return jsonify({"timezone": settings.clinic_timezone, "dates": days})


@booking_api.get("/slots")
def booking_slots():
    _rate_limit("public-availability", 120, 60)
    from config import Settings

    settings = Settings.load(current_app.config)
    zone = settings.timezone()
    if zone is None:
        raise APIError("Онлайн-запись временно недоступна", 503)
    try:
        day = parse_date(request.args.get("date"))
        slots = available_slots(current_app.config["DATABASE_PATH"], day, zone)
    except ValueError as error:
        raise APIError(str(error), 400) from error
    except sqlite3.OperationalError as error:
        raise APIError("Расписание временно недоступно", 503) from error
    return jsonify({"date": day.isoformat(), "timezone": settings.clinic_timezone, "slots": slots})


@booking_api.post("/appointments")
def book_appointment():
    from config import Settings

    settings = Settings.load(current_app.config)
    zone = settings.timezone()
    if zone is None or not settings.privacy_policy_is_configured():
        raise APIError("Онлайн-запись временно недоступна", 503)
    _rate_limit("public-appointments", 10, 900)
    try:
        data = require_object(request.get_json(silent=True))
        slot_id, patient_name, patient_phone = validate_patient(data)
        key = parse_idempotency(data)
        result, created = create_appointment(
            current_app.config["DATABASE_PATH"],
            slot_id=slot_id,
            patient_name=patient_name,
            patient_phone=patient_phone,
            idempotency=key,
            consent_version=settings.privacy_policy_version,
            secret=current_app.config["SECRET_KEY"],
            zone=zone,
        )
    except ValueError as error:
        raise APIError(str(error), 400) from error
    except LookupError as error:
        raise APIError(str(error), 409) from error
    except sqlite3.OperationalError as error:
        raise APIError("Запись временно недоступна. Попробуйте позже", 503) from error
    return jsonify(result), 201 if created else 200
