from __future__ import annotations

import hashlib
import hmac
import json
import sqlite3
import uuid
from datetime import date
from pathlib import Path
from zoneinfo import ZoneInfo

from backend.booking.time_utils import local_clock, local_date, local_day_bounds, utc_now
from backend.booking.validators import idempotency_key
from database import open_connection


class PolicyVersionChanged(LookupError):
    pass


class CancelledAppointmentRequest(LookupError):
    pass


class SlotUnavailable(LookupError):
    pass


class SlotChanged(LookupError):
    pass


def available_dates(database_path: str | Path, start_day: date, end_day: date, zone: ZoneInfo) -> list[dict]:
    range_start, _ = local_day_bounds(start_day, zone)
    _, range_end = local_day_bounds(end_day, zone)
    now = utc_now()
    with open_connection(database_path) as connection:
        rows = connection.execute(
            "SELECT s.starts_at, s.ends_at FROM appointment_slots AS s "
            "WHERE s.starts_at >= ? AND s.starts_at < ? AND s.starts_at > ? AND s.is_available = 1 "
            "AND NOT EXISTS (SELECT 1 FROM appointments AS a WHERE a.slot_id = s.id AND a.status = 'booked') "
            "ORDER BY s.starts_at",
            (range_start, range_end, now),
        ).fetchall()
    counts: dict[str, int] = {}
    for row in rows:
        day = local_date(row["starts_at"], zone)
        counts[day] = counts.get(day, 0) + 1
    return [{"date": day, "available_count": count} for day, count in sorted(counts.items())]


def available_slots(database_path: str | Path, day: date, zone: ZoneInfo) -> list[dict]:
    start, end = local_day_bounds(day, zone)
    now = utc_now()
    with open_connection(database_path) as connection:
        rows = connection.execute(
            "SELECT s.id, s.starts_at, s.ends_at FROM appointment_slots AS s "
            "WHERE s.starts_at >= ? AND s.starts_at < ? AND s.starts_at > ? AND s.is_available = 1 "
            "AND NOT EXISTS (SELECT 1 FROM appointments AS a WHERE a.slot_id = s.id AND a.status = 'booked') "
            "ORDER BY s.starts_at",
            (start, end, now),
        ).fetchall()
    return [
        {
            "id": row["id"],
            "starts_at": row["starts_at"],
            "ends_at": row["ends_at"],
            "start": local_clock(row["starts_at"], zone),
            "end": local_clock(row["ends_at"], zone),
            "duration_minutes": (row["ends_at"] - row["starts_at"]) // 60,
        }
        for row in rows
    ]


def _fingerprint(secret: str, values: dict) -> str:
    raw = json.dumps(values, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hmac.new(secret.encode("utf-8"), raw, hashlib.sha256).hexdigest()


def _public_result(row: sqlite3.Row, zone: ZoneInfo) -> dict:
    return {
        "success": True,
        "booking_id": row["public_id"],
        "date": local_date(row["starts_at"], zone),
        "start": local_clock(row["starts_at"], zone),
        "end": local_clock(row["ends_at"], zone),
        "duration_minutes": (row["ends_at"] - row["starts_at"]) // 60,
    }


def create_appointment(
    database_path: str | Path,
    *,
    slot_id: int,
    patient_name: str,
    patient_phone: str,
    idempotency: str,
    slot_starts_at: int,
    slot_ends_at: int,
    consent_version: str,
    current_consent_version: str,
    secret: str,
    zone: ZoneInfo,
) -> tuple[dict, bool]:
    fingerprint = _fingerprint(secret, {
        "slot_id": slot_id,
        "patient_name": patient_name,
        "patient_phone": patient_phone,
        "slot_starts_at": slot_starts_at,
        "slot_ends_at": slot_ends_at,
        "consent_version": consent_version,
    })
    with open_connection(database_path) as connection:
        connection.execute("BEGIN IMMEDIATE")
        try:
            now = utc_now()
            previous = connection.execute(
                "SELECT a.public_id, s.starts_at, s.ends_at, a.request_fingerprint, a.status "
                "FROM appointments AS a JOIN appointment_slots AS s ON s.id = a.slot_id "
                "WHERE a.idempotency_key = ?",
                (idempotency,),
            ).fetchone()
            if previous:
                if not hmac.compare_digest(previous["request_fingerprint"], fingerprint):
                    connection.rollback()
                    raise LookupError("Этот ключ запроса уже использован с другими данными")
                if previous["status"] == "cancelled":
                    connection.rollback()
                    raise CancelledAppointmentRequest(
                        "Эта запись была отменена. Для новой записи используйте новое время и новый ключ запроса."
                    )
                result = _public_result(previous, zone)
                connection.commit()
                return result, False

            if consent_version != current_consent_version:
                connection.rollback()
                raise PolicyVersionChanged(
                    "Версия политики обработки данных изменилась. Ознакомьтесь с актуальной политикой и подтвердите согласие."
                )

            slot = connection.execute(
                "SELECT id, starts_at, ends_at, is_available FROM appointment_slots WHERE id = ?",
                (slot_id,),
            ).fetchone()
            if not slot:
                connection.rollback()
                raise SlotUnavailable("Выбранное время уже занято или больше недоступно")
            if slot["starts_at"] != slot_starts_at or slot["ends_at"] != slot_ends_at:
                connection.rollback()
                raise SlotChanged("Время консультации изменилось. Пожалуйста, выберите удобное время заново")
            if not slot["is_available"] or slot["starts_at"] <= now:
                connection.rollback()
                raise SlotUnavailable("Выбранное время уже занято или больше недоступно")
            overlap = connection.execute(
                "SELECT 1 FROM appointments AS a JOIN appointment_slots AS s ON s.id = a.slot_id "
                "WHERE a.status = 'booked' AND s.starts_at < ? AND s.ends_at > ? LIMIT 1",
                (slot["ends_at"], slot["starts_at"]),
            ).fetchone()
            if overlap:
                connection.rollback()
                raise SlotUnavailable("Выбранное время уже занято или пересекается с существующей записью")

            public_id = str(uuid.uuid4())
            connection.execute(
                "INSERT INTO appointments (public_id, slot_id, patient_name, patient_phone, status, "
                "idempotency_key, request_fingerprint, consent_at, consent_version, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, 'booked', ?, ?, ?, ?, ?, ?)",
                (public_id, slot_id, patient_name, patient_phone, idempotency, fingerprint,
                 now, consent_version, now, now),
            )
            connection.execute(
                "UPDATE appointment_slots SET is_available = 0, updated_at = ? WHERE id = ?",
                (now, slot_id),
            )
            saved = connection.execute(
                "SELECT a.public_id, s.starts_at, s.ends_at FROM appointments AS a "
                "JOIN appointment_slots AS s ON s.id = a.slot_id WHERE a.public_id = ?",
                (public_id,),
            ).fetchone()
            connection.commit()
            return _public_result(saved, zone), True
        except Exception:
            if connection.in_transaction:
                connection.rollback()
            raise


def parse_idempotency(data: dict) -> str:
    return idempotency_key(data)
