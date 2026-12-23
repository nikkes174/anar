from __future__ import annotations

import argparse
import asyncio
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

import asyncpg

from miniapp.config import CoreSettings
from miniapp.migrate import _dsn


def _utc(value: int | None) -> datetime | None:
    return datetime.fromtimestamp(value, timezone.utc) if value is not None else None


def _read_source(path: Path) -> tuple[list[sqlite3.Row], list[sqlite3.Row]]:
    if not path.is_file():
        raise FileNotFoundError(f"Файл SQLite не найден: {path}")
    uri = f"file:{path.resolve().as_posix()}?mode=ro"
    connection = sqlite3.connect(uri, uri=True)
    connection.row_factory = sqlite3.Row
    try:
        tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {"appointment_slots", "appointments"}.issubset(tables):
            raise RuntimeError("SQLite не содержит ожидаемую схему расписания сайта")
        slots = connection.execute("SELECT id, starts_at, ends_at, is_available, created_at, updated_at FROM appointment_slots ORDER BY id").fetchall()
        appointments = connection.execute("SELECT id, public_id, slot_id, patient_name, patient_phone, status, idempotency_key, request_fingerprint, consent_at, consent_version, created_at, updated_at, cancelled_at FROM appointments ORDER BY id").fetchall()
        return slots, appointments
    finally:
        connection.close()


async def import_legacy(database_url: str, source_path: Path, *, dry_run: bool = False) -> tuple[int, int]:
    slots, appointments = _read_source(source_path)
    if dry_run:
        return len(slots), len(appointments)
    connection = await asyncpg.connect(_dsn(database_url), command_timeout=60)
    slot_mapping: dict[int, int] = {}
    imported_slots = 0
    imported_appointments = 0
    try:
        async with connection.transaction():
            await connection.execute("SELECT pg_advisory_xact_lock(hashtextextended($1, 0))", "anar-legacy-site-import")
            for row in slots:
                old_id = int(row["id"])
                legacy_id = str(old_id)
                existing = await connection.fetchval("SELECT id FROM availability_slots WHERE source='legacy-site' AND legacy_id=$1", legacy_id)
                if existing is None:
                    await connection.execute(
                        "INSERT INTO availability_slots(id, starts_at, ends_at, status, source, legacy_id, created_at, updated_at) "
                        "VALUES ($1,$2,$3,$4,'legacy-site',$5,$6,$7) ON CONFLICT DO NOTHING",
                        old_id, _utc(row["starts_at"]), _utc(row["ends_at"]), "free" if row["is_available"] else "closed", legacy_id,
                        _utc(row["created_at"]), _utc(row["updated_at"]),
                    )
                    existing = await connection.fetchval("SELECT id FROM availability_slots WHERE source='legacy-site' AND legacy_id=$1", legacy_id)
                    if existing is None:
                        existing = await connection.fetchval(
                            "INSERT INTO availability_slots(starts_at, ends_at, status, source, legacy_id, created_at, updated_at) "
                            "VALUES ($1,$2,$3,'legacy-site',$4,$5,$6) RETURNING id",
                            _utc(row["starts_at"]), _utc(row["ends_at"]), "free" if row["is_available"] else "closed", legacy_id,
                            _utc(row["created_at"]), _utc(row["updated_at"]),
                        )
                    imported_slots += 1
                slot_mapping[old_id] = int(existing)

            for row in appointments:
                old_key = str(row["idempotency_key"])
                existing = await connection.fetchrow("SELECT c.id, r.id AS reservation_id FROM consultations c JOIN booking_reservations r ON r.id=c.reservation_id WHERE c.source='website' AND c.legacy_id=$1", old_key)
                if existing:
                    continue
                slot_id = slot_mapping.get(int(row["slot_id"]))
                if slot_id is None:
                    raise RuntimeError("Запись ссылается на неизвестный SQLite слот")
                slot = await connection.fetchrow("SELECT id, specialist_id, starts_at, ends_at FROM availability_slots WHERE id=$1", slot_id)
                if slot is None:
                    raise RuntimeError("Не удалось восстановить слот записи")
                active = row["status"] == "booked"
                public_id = UUID(row["public_id"])
                reservation_id = public_id if await connection.fetchval("SELECT 1 FROM booking_reservations WHERE id=$1", public_id) is None else uuid.uuid4()
                consultation_id = public_id if await connection.fetchval("SELECT 1 FROM consultations WHERE id=$1", public_id) is None else uuid.uuid4()
                await connection.execute(
                    "INSERT INTO booking_reservations(id,slot_id,specialist_id,starts_at,ends_at,status,source,legacy_id,created_at,updated_at) "
                    "VALUES($1,$2,$3,$4,$5,$6,'website',$7,$8,$9)",
                    reservation_id, slot_id, slot["specialist_id"], slot["starts_at"], slot["ends_at"], "booked" if active else "canceled", old_key,
                    _utc(row["created_at"]), _utc(row["updated_at"]),
                )
                await connection.execute(
                    "INSERT INTO consultations(id,reservation_id,patient_name,contact_phone,booking_fingerprint,privacy_policy_version,privacy_policy_accepted_at,status,source,legacy_id,created_at,updated_at) "
                    "VALUES($1,$2,$3,$4,$5,$6,$7,$8,'website',$9,$10,$11) ON CONFLICT DO NOTHING",
                    consultation_id, reservation_id, row["patient_name"], row["patient_phone"], row["request_fingerprint"], row["consent_version"],
                    _utc(row["consent_at"]), "scheduled" if active else "canceled", old_key, _utc(row["created_at"]), _utc(row["updated_at"]),
                )
                await connection.execute(
                    "INSERT INTO consultation_history(id,consultation_id,action,old_reservation_id,new_reservation_id,detail,created_at) "
                    "VALUES($1,$2,$3,NULL,$4,'{}'::jsonb,$5)", uuid.uuid4(), consultation_id, "scheduled" if active else "canceled",
                    reservation_id, _utc(row["created_at"]),
                )
                if not active:
                    await connection.execute("UPDATE booking_reservations SET status='canceled' WHERE id=$1", reservation_id)
                imported_appointments += 1
            await connection.execute("SELECT setval(pg_get_serial_sequence('availability_slots','id'), COALESCE((SELECT MAX(id) FROM availability_slots),1), true)")
        return imported_slots, imported_appointments
    finally:
        await connection.close()


async def main() -> int:
    parser = argparse.ArgumentParser(description="Перенос расписания и записей Flask из SQLite в Mini App PostgreSQL.")
    parser.add_argument("--sqlite", type=Path, required=True, help="Исходный SQLite-файл; открывается только для чтения")
    parser.add_argument("--dry-run", action="store_true", help="Проверить исходную схему и вывести только число строк")
    args = parser.parse_args()
    settings = CoreSettings.load()
    if not settings.database_url and not args.dry_run:
        raise SystemExit("MINIAPP_DATABASE_URL не настроен")
    slots, appointments = await import_legacy(settings.database_url, args.sqlite, dry_run=args.dry_run)
    label = "Проверено" if args.dry_run else "Перенесено"
    print(f"{label}: {slots} интервалов, {appointments} записей")
    return 0


if __name__ == "__main__":
    asyncio.run(main())
