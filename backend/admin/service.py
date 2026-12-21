from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path
from zoneinfo import ZoneInfo

from backend.booking.time_utils import (
    local_clock,
    local_date,
    local_day_bounds,
    local_datetime_text,
    utc_now,
)
from backend.booking.validators import generate_slot_candidates
from database import open_connection


def _appointment_item(row: sqlite3.Row, zone: ZoneInfo) -> dict:
    return {
        "id": row["appointment_id"],
        "booking_id": row["public_id"],
        "patient_name": row["patient_name"],
        "patient_phone": row["patient_phone"],
        "status": row["status"],
        "date": local_date(row["starts_at"], zone),
        "start": local_clock(row["starts_at"], zone),
        "end": local_clock(row["ends_at"], zone),
        "duration_minutes": (row["ends_at"] - row["starts_at"]) // 60,
        "created_at": local_datetime_text(row["created_at"], zone),
        "cancelled_at": local_datetime_text(row["cancelled_at"], zone) if row["cancelled_at"] else None,
    }


def _appointment_select() -> str:
    return (
        "SELECT a.id AS appointment_id, a.public_id, a.patient_name, a.patient_phone, a.status, a.created_at, a.cancelled_at, "
        "s.starts_at, s.ends_at FROM appointments AS a JOIN appointment_slots AS s ON s.id = a.slot_id "
    )


def dashboard(database_path: str | Path, zone: ZoneInfo) -> dict:
    now = utc_now()
    today = date.fromisoformat(local_date(now, zone))
    today_start, today_end = local_day_bounds(today, zone)
    with open_connection(database_path) as connection:
        count_today = connection.execute(
            "SELECT COUNT(*) FROM appointments AS a JOIN appointment_slots AS s ON s.id = a.slot_id "
            "WHERE a.status = 'booked' AND s.starts_at >= ? AND s.starts_at < ?",
            (today_start, today_end),
        ).fetchone()[0]
        upcoming_count = connection.execute(
            "SELECT COUNT(*) FROM appointments AS a JOIN appointment_slots AS s ON s.id = a.slot_id "
            "WHERE a.status = 'booked' AND s.starts_at >= ?", (now,)
        ).fetchone()[0]
        free_today = connection.execute(
            "SELECT COUNT(*) FROM appointment_slots AS s WHERE s.starts_at >= ? AND s.starts_at < ? "
            "AND s.starts_at > ? AND s.is_available = 1 AND NOT EXISTS "
            "(SELECT 1 FROM appointments AS a WHERE a.slot_id = s.id AND a.status = 'booked')",
            (today_start, today_end, now),
        ).fetchone()[0]
        rows = connection.execute(
            _appointment_select() + "WHERE a.status = 'booked' AND s.starts_at >= ? "
            "ORDER BY s.starts_at LIMIT 10", (now,)
        ).fetchall()
    return {
        "today_appointments": count_today,
        "upcoming_appointments": upcoming_count,
        "free_slots_today": free_today,
        "upcoming": [_appointment_item(row, zone) for row in rows],
    }


def schedule(database_path: str | Path, start: date, end: date, zone: ZoneInfo) -> dict:
    if end < start or (end - start).days > 62:
        raise ValueError("Диапазон расписания должен составлять не более 63 дней")
    range_start, _ = local_day_bounds(start, zone)
    _, range_end = local_day_bounds(end, zone)
    now = utc_now()
    with open_connection(database_path) as connection:
        rows = connection.execute(
            "SELECT s.id AS slot_id, s.starts_at, s.ends_at, s.is_available, "
            "a.id AS appointment_id, a.public_id, a.patient_name, a.patient_phone, a.status, a.created_at, a.cancelled_at "
            "FROM appointment_slots AS s LEFT JOIN appointments AS a ON a.slot_id = s.id "
            "WHERE s.starts_at >= ? AND s.starts_at < ? ORDER BY s.starts_at, a.created_at",
            (range_start, range_end),
        ).fetchall()
    slots: dict[int, dict] = {}
    for row in rows:
        slot = slots.setdefault(row["slot_id"], {
            "id": row["slot_id"],
            "date": local_date(row["starts_at"], zone),
            "start": local_clock(row["starts_at"], zone),
            "end": local_clock(row["ends_at"], zone),
            "starts_at": row["starts_at"],
            "ends_at": row["ends_at"],
            "duration_minutes": (row["ends_at"] - row["starts_at"]) // 60,
            "is_available": bool(row["is_available"] and row["starts_at"] > now),
            "is_past": row["starts_at"] <= now,
            "appointments": [],
        })
        if row["appointment_id"] is not None:
            slot["appointments"].append(_appointment_item(row, zone))
    return {"timezone": zone.key, "slots": list(slots.values())}


def _conflicts(
    connection: sqlite3.Connection,
    candidates: list[dict],
    zone: ZoneInfo,
    exclude_id: int | None = None,
) -> list[dict]:
    conflicts = []
    for candidate in candidates:
        sql = "SELECT starts_at, ends_at FROM appointment_slots WHERE starts_at < ? AND ends_at > ?"
        params: list[object] = [candidate["ends_at"], candidate["starts_at"]]
        if exclude_id is not None:
            sql += " AND id != ?"
            params.append(exclude_id)
        rows = connection.execute(sql, params).fetchall()
        for row in rows:
            conflicts.append({
                "date": candidate["date"],
                "start": candidate["start"],
                "end": candidate["end"],
                "conflicts_with_date": local_date(row["starts_at"], zone),
                "conflicts_with_start": local_clock(row["starts_at"], zone),
                "conflicts_with_end": local_clock(row["ends_at"], zone),
            })
    return conflicts


def create_slots(database_path: str | Path, data: dict, admin_id: int, zone: ZoneInfo) -> list[dict]:
    candidates = generate_slot_candidates(data, zone)
    created_ids: list[int] = []
    with open_connection(database_path) as connection:
        connection.execute("BEGIN IMMEDIATE")
        try:
            now = utc_now()
            if any(candidate["starts_at"] <= now for candidate in candidates):
                connection.rollback()
                raise ValueError("Нельзя создавать доступное время в прошлом")
            conflicts = _conflicts(connection, candidates, zone)
            if conflicts:
                connection.rollback()
                raise LookupError(conflicts)
            for candidate in candidates:
                cursor = connection.execute(
                    "INSERT INTO appointment_slots(starts_at, ends_at, is_available, created_by_admin_id, created_at, updated_at) "
                    "VALUES (?, ?, 1, ?, ?, ?)",
                    (candidate["starts_at"], candidate["ends_at"], admin_id, now, now),
                )
                created_ids.append(cursor.lastrowid)
            connection.commit()
        except Exception:
            if connection.in_transaction:
                connection.rollback()
            raise
    return [
        {
            "id": slot_id,
            **{key: value for key, value in candidate.items() if key not in {"starts_at", "ends_at"}},
            "is_available": True,
            "is_past": False,
        }
        for slot_id, candidate in zip(created_ids, candidates, strict=True)
    ]


def update_slot(database_path: str | Path, slot_id: int, data: dict, zone: ZoneInfo) -> dict:
    allowed = {"is_available", "date", "start", "end"}
    if not data or set(data) - allowed:
        raise ValueError("Укажите допустимые поля интервала")
    has_time = any(key in data for key in ("date", "start", "end"))
    if has_time and not all(key in data for key in ("date", "start", "end")):
        raise ValueError("Для изменения времени укажите дату, начало и окончание")
    if "is_available" in data and not isinstance(data["is_available"], bool):
        raise ValueError("Доступность должна быть логическим значением")
    candidate = generate_slot_candidates({**data, "mode": "single"}, zone)[0] if has_time else None
    with open_connection(database_path) as connection:
        connection.execute("BEGIN IMMEDIATE")
        try:
            now = utc_now()
            current = connection.execute(
                "SELECT * FROM appointment_slots WHERE id = ?", (slot_id,)
            ).fetchone()
            if not current:
                connection.rollback()
                raise LookupError("Интервал не найден")
            if candidate:
                history = connection.execute(
                    "SELECT 1 FROM appointments WHERE slot_id = ? LIMIT 1", (slot_id,)
                ).fetchone()
                if history:
                    connection.rollback()
                    raise LookupError("Интервал с историей записей нельзя переносить")
                conflicts = _conflicts(connection, [candidate], zone, exclude_id=slot_id)
                if conflicts:
                    connection.rollback()
                    raise LookupError({"conflicts": conflicts})
            new_available = int(data.get("is_available", current["is_available"]))
            starts_at = int(candidate["starts_at"]) if candidate else current["starts_at"]
            ends_at = int(candidate["ends_at"]) if candidate else current["ends_at"]
            if candidate and starts_at <= now:
                connection.rollback()
                raise ValueError("Нельзя переносить интервал в прошедшее время")
            active_booking = connection.execute(
                "SELECT 1 FROM appointments WHERE slot_id = ? AND status = 'booked' LIMIT 1", (slot_id,)
            ).fetchone()
            if new_available and active_booking:
                connection.rollback()
                raise LookupError("Занятый интервал нельзя открыть для новой записи")
            if new_available and starts_at <= now:
                connection.rollback()
                raise LookupError("Прошедший интервал нельзя открыть для записи")
            connection.execute(
                "UPDATE appointment_slots SET starts_at = ?, ends_at = ?, is_available = ?, updated_at = ? WHERE id = ?",
                (starts_at, ends_at, new_available, now, slot_id),
            )
            connection.commit()
        except Exception:
            if connection.in_transaction:
                connection.rollback()
            raise
    return {
        "id": slot_id,
        "date": local_date(starts_at, zone),
        "start": local_clock(starts_at, zone),
        "end": local_clock(ends_at, zone),
        "is_available": bool(new_available),
    }


def delete_slot(database_path: str | Path, slot_id: int) -> None:
    with open_connection(database_path) as connection:
        connection.execute("BEGIN IMMEDIATE")
        try:
            if not connection.execute("SELECT 1 FROM appointment_slots WHERE id = ?", (slot_id,)).fetchone():
                connection.rollback()
                raise LookupError("Интервал не найден")
            if connection.execute("SELECT 1 FROM appointments WHERE slot_id = ? LIMIT 1", (slot_id,)).fetchone():
                connection.rollback()
                raise LookupError("Интервал с историей записей удалить нельзя")
            connection.execute("DELETE FROM appointment_slots WHERE id = ?", (slot_id,))
            connection.commit()
        except Exception:
            if connection.in_transaction:
                connection.rollback()
            raise


def list_appointments(
    database_path: str | Path,
    zone: ZoneInfo,
    *,
    period: str,
    search: str,
    page: int,
    per_page: int,
    start: date | None = None,
    end: date | None = None,
) -> dict:
    now = utc_now()
    clauses: list[str] = []
    params: list[object] = []
    if period == "today":
        local_today = date.fromisoformat(local_date(now, zone))
        day_start, day_end = local_day_bounds(local_today, zone)
        clauses.extend(["s.starts_at >= ?", "s.starts_at < ?"])
        params.extend([day_start, day_end])
    elif period == "upcoming":
        clauses.extend(["a.status = 'booked'", "s.starts_at >= ?"])
        params.append(now)
    elif period == "past":
        clauses.extend(["a.status = 'booked'", "s.starts_at < ?"])
        params.append(now)
    elif period == "cancelled":
        clauses.append("a.status = 'cancelled'")
    elif period == "range":
        if start is None or end is None or end < start or (end - start).days > 62:
            raise ValueError("Укажите корректный диапазон не более 63 дней")
        range_start, _ = local_day_bounds(start, zone)
        _, range_end = local_day_bounds(end, zone)
        clauses.extend(["s.starts_at >= ?", "s.starts_at < ?"])
        params.extend([range_start, range_end])
    elif period != "all":
        raise ValueError("Неизвестный фильтр записей")
    if search:
        needle = f"%{search}%"
        terms = ["a.patient_name LIKE ?", "a.public_id LIKE ?"]
        params.extend([needle, needle])
        phone_digits = "".join(character for character in search if character.isdigit())
        if phone_digits:
            terms.append("replace(a.patient_phone, '+', '') LIKE ?")
            params.append(f"%{phone_digits}%")
        clauses.append("(" + " OR ".join(terms) + ")")
    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    offset = (page - 1) * per_page
    with open_connection(database_path) as connection:
        count = connection.execute(
            "SELECT COUNT(*) FROM appointments AS a JOIN appointment_slots AS s ON s.id = a.slot_id" + where,
            params,
        ).fetchone()[0]
        order = "ASC" if period == "upcoming" else "DESC"
        rows = connection.execute(
            _appointment_select() + where + f" ORDER BY s.starts_at {order}, a.created_at {order} LIMIT ? OFFSET ?",
            [*params, per_page, offset],
        ).fetchall()
    return {
        "items": [_appointment_item(row, zone) for row in rows],
        "page": page,
        "per_page": per_page,
        "total": count,
        "pages": max(1, (count + per_page - 1) // per_page),
    }


def appointment_detail(database_path: str | Path, appointment_id: int, zone: ZoneInfo) -> dict | None:
    with open_connection(database_path) as connection:
        row = connection.execute(
            _appointment_select() + "WHERE a.id = ?", (appointment_id,)
        ).fetchone()
    return _appointment_item(row, zone) if row else None


def cancel_appointment(
    database_path: str | Path,
    appointment_id: int,
    admin_id: int,
    reopen_slot: bool,
    zone: ZoneInfo,
) -> dict:
    with open_connection(database_path) as connection:
        connection.execute("BEGIN IMMEDIATE")
        try:
            now = utc_now()
            row = connection.execute(
                "SELECT a.id, a.public_id, a.status, s.id AS slot_id, s.starts_at, s.ends_at "
                "FROM appointments AS a JOIN appointment_slots AS s ON s.id = a.slot_id WHERE a.id = ?",
                (appointment_id,),
            ).fetchone()
            if not row:
                connection.rollback()
                raise LookupError("Запись не найдена")
            if row["status"] != "booked":
                connection.rollback()
                raise LookupError("Запись уже отменена")
            if reopen_slot and row["starts_at"] <= now:
                connection.rollback()
                raise ValueError("Прошедшее время нельзя открыть для записи")
            connection.execute(
                "UPDATE appointments SET status = 'cancelled', cancelled_at = ?, cancelled_by_admin_id = ?, updated_at = ? "
                "WHERE id = ? AND status = 'booked'",
                (now, admin_id, now, appointment_id),
            )
            if reopen_slot:
                connection.execute(
                    "UPDATE appointment_slots SET is_available = 1, updated_at = ? WHERE id = ?",
                    (now, row["slot_id"]),
                )
            connection.commit()
        except Exception:
            if connection.in_transaction:
                connection.rollback()
            raise
    result = appointment_detail(database_path, appointment_id, zone)
    return result
