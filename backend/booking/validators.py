from __future__ import annotations

import re
import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from backend.booking.time_utils import (
    local_slot_timestamps,
    parse_clock,
    parse_date,
)


PHONE_CHARS = re.compile(r"[^0-9+]")
PHONE_INPUT = re.compile(r"^[0-9+()\s.-]+$")
MAX_BULK_SLOT_COUNT = 1000
SQLITE_INTEGER_MAX = (1 << 63) - 1


def sqlite_identifier(value: object, name: str = "идентификатор") -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= SQLITE_INTEGER_MAX:
        raise ValueError(f"Некорректный {name}")
    return value


def require_object(value: object) -> dict:
    if not isinstance(value, dict):
        raise ValueError("Ожидался объект JSON")
    return value


def validate_patient(data: dict) -> tuple[int, str, str]:
    try:
        slot_id = sqlite_identifier(data.get("slot_id"), "идентификатор интервала")
    except ValueError as error:
        raise ValueError("Выберите доступное время") from error
    name = data.get("patient_name")
    if not isinstance(name, str):
        raise ValueError("Укажите имя")
    name = " ".join(name.split())
    if len(name) < 2 or len(name) > 100 or any(ord(char) < 32 for char in name):
        raise ValueError("Имя должно содержать от 2 до 100 символов")
    phone = data.get("patient_phone")
    if not isinstance(phone, str):
        raise ValueError("Укажите номер телефона")
    if not PHONE_INPUT.fullmatch(phone):
        raise ValueError("Укажите корректный номер телефона")
    phone = PHONE_CHARS.sub("", phone)
    if phone.startswith("00"):
        phone = "+" + phone[2:]
    if phone.startswith("+"):
        valid = phone[1:].isdigit() and 7 <= len(phone[1:]) <= 15 and phone[1] != "0"
    else:
        valid = phone.isdigit() and 7 <= len(phone) <= 15 and phone[0] != "0"
    if not valid:
        raise ValueError("Укажите номер телефона с кодом страны")
    if not phone.startswith("+"):
        phone = "+" + phone
    if data.get("consent") is not True:
        raise ValueError("Для записи необходимо согласие на обработку данных")
    return slot_id, name, phone


def validate_slot_snapshot(data: dict) -> tuple[int, int]:
    starts_at = data.get("slot_starts_at")
    ends_at = data.get("slot_ends_at")
    if any(
        isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= SQLITE_INTEGER_MAX
        for value in (starts_at, ends_at)
    ):
        raise ValueError("Обновите расписание и выберите время заново")
    if ends_at <= starts_at:
        raise ValueError("Некорректные границы интервала")
    return starts_at, ends_at


def idempotency_key(data: dict) -> str:
    try:
        return str(uuid.UUID(str(data.get("idempotency_key", ""))))
    except (ValueError, AttributeError) as error:
        raise ValueError("Не удалось проверить запрос. Обновите страницу и повторите попытку") from error


def _dates(value: object) -> list:
    if not isinstance(value, list) or not value or len(value) > 90:
        raise ValueError("Выберите от одной до 90 дат")
    parsed = [parse_date(item) for item in value]
    if len(set(parsed)) != len(parsed):
        raise ValueError("Каждую дату можно указать только один раз")
    return parsed


def generate_slot_candidates(data: dict, zone: ZoneInfo) -> list[dict[str, int | str]]:
    mode = data.get("mode", "single")
    if not isinstance(mode, str) or mode not in {"single", "series"}:
        raise ValueError("Выберите поддерживаемый режим создания времени")
    raw_dates = data.get("dates")
    if raw_dates is None:
        raw_dates = [data.get("date")]
    days = _dates(raw_dates)
    start_clock = parse_clock(data.get("start"))
    end_clock = parse_clock(data.get("end"))
    if end_clock <= start_clock:
        raise ValueError("Окончание рабочего интервала должно быть позже начала")

    duration = None
    if mode == "series":
        raw_duration = data.get("duration_minutes")
        if isinstance(raw_duration, bool) or not isinstance(raw_duration, int) or not 1 <= raw_duration <= 1440:
            raise ValueError("Продолжительность должна быть от 1 до 1440 минут")
        duration = raw_duration

    candidates: list[dict[str, int | str]] = []
    for day in days:
        if duration is None:
            start_ts, end_ts = local_slot_timestamps(day, start_clock, end_clock, zone)
            pairs = [(start_ts, end_ts)]
        else:
            cursor = datetime.combine(day, start_clock)
            finish = datetime.combine(day, end_clock)
            pairs = []
            while cursor + timedelta(minutes=duration) <= finish:
                interval_end = cursor + timedelta(minutes=duration)
                start_ts, end_ts = local_slot_timestamps(day, cursor.time(), interval_end.time(), zone)
                pairs.append((start_ts, end_ts))
                cursor = interval_end
            if not pairs:
                raise ValueError("Продолжительность не помещается в указанный рабочий интервал")
        if len(candidates) + len(pairs) > MAX_BULK_SLOT_COUNT:
            raise ValueError(f"За одну операцию можно создать не более {MAX_BULK_SLOT_COUNT} интервалов")
        for start_ts, end_ts in pairs:
            candidates.append({
                "date": day.isoformat(),
                "start": start_clock.strftime("%H:%M") if duration is None else datetime.fromtimestamp(start_ts, zone).strftime("%H:%M"),
                "end": end_clock.strftime("%H:%M") if duration is None else datetime.fromtimestamp(end_ts, zone).strftime("%H:%M"),
                "starts_at": start_ts,
                "ends_at": end_ts,
                "duration_minutes": (end_ts - start_ts) // 60,
            })
    return candidates
