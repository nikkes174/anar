"""Seed synthetic habit browser users in a dedicated, empty local QA database."""
import asyncio
import os
import uuid
from urllib.parse import urlsplit

import asyncpg


def database_url():
    url = os.environ.get("MINIAPP_DATABASE_URL", "").replace("postgresql+asyncpg://", "postgresql://", 1)
    parsed = urlsplit(url)
    if (os.environ.get("ANAR_TEST_DATABASE_ISOLATED") != "1"
            or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}
            or parsed.path not in {"/anar_test_habits_browser", "/anar_test_habits_browser_final"}):
        raise RuntimeError("Use the dedicated local anar_test_habits_browser database")
    return url


def client_tid(engine, width):
    return 200000 + (1000 if engine == "webkit" else 0) + width


def client_name(engine, width):
    return f"Habit QA {engine} {width}"


async def main():
    connection = await asyncpg.connect(database_url())
    try:
        async with connection.transaction():
            if await connection.fetchval("SELECT count(*) FROM users"):
                raise RuntimeError("Browser database must be empty before seeding")
            admin_id = await connection.fetchval(
                "INSERT INTO admin_users(username,password_hash,role,telegram_user_id,is_active) "
                "VALUES('synthetic-browser-owner','!','owner',123456,true) RETURNING id")
            clients = [(client_tid(engine, width), client_name(engine, width))
                       for engine in ("chromium", "webkit") for width in (320, 360, 375, 390, 414, 430, 1440)]
            for tid, name in [(123456, "Habit QA Admin"), *clients]:
                uid = await connection.fetchval(
                    "INSERT INTO users(telegram_user_id,first_name,timezone) VALUES($1,$2,'Europe/Moscow') RETURNING id",
                    tid, name)
                if tid == 123456:
                    continue
                oid = uuid.uuid4()
                await connection.execute(
                    "INSERT INTO orders(id,client_id,service_id,service_version,payment_state,amount_cents,currency,"
                    "terms_version,idempotency_key,request_fingerprint) "
                    "SELECT $1,$2,id,1,'paid',700000,'RUB','test',$3,$4 FROM services WHERE slug='consultation'",
                    oid, uid, str(oid), "a" * 64)
                await connection.execute(
                    "INSERT INTO access_grants(id,order_id,client_id,grant_type,status,starts_at) "
                    "VALUES($1,$2,$3,'cabinet','active',now()-interval '1 day')", uuid.uuid4(), oid, uid)
                program_order, program_id = uuid.uuid4(), uuid.uuid4()
                await connection.execute(
                    "INSERT INTO orders(id,client_id,service_id,service_version,amount_cents,currency,terms_version,"
                    "idempotency_key,request_fingerprint) SELECT $1,$2,id,current_version,700000,'RUB','test',$3,$4 "
                    "FROM services WHERE service_type='accompaniment' LIMIT 1",
                    program_order, uid, str(program_order), "b" * 64)
                await connection.execute(
                    "INSERT INTO programs(id,order_id,client_id,status,duration_days,starts_on,ends_on) "
                    "VALUES($1,$2,$3,'active',30,current_date-1,current_date+28)", program_id, program_order, uid)
                await connection.execute(
                    "INSERT INTO program_periods(id,program_id,starts_on,ends_on,amount_cents,payment_status,"
                    "payment_source,payment_marked_by) VALUES($1,$2,current_date-1,current_date+28,700000,'paid','manual',$3)",
                    uuid.uuid4(), program_id, admin_id)
                await connection.execute(
                    "INSERT INTO access_grants(id,order_id,client_id,grant_type,status,starts_at) "
                    "VALUES($1,$2,$3,'accompaniment','active',now()-interval '1 day')", uuid.uuid4(), program_order, uid)
    finally:
        await connection.close()


if __name__ == "__main__":
    asyncio.run(main())
