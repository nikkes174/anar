import os
import unittest
import uuid
from datetime import datetime, timezone
from urllib.parse import urlsplit

import asyncpg

from miniapp.migrate import MIGRATIONS_DIR, _dsn, migration_files


class HistoryMigrationTest(unittest.IsolatedAsyncioTestCase):
    async def test_legacy_business_history_is_preserved(self):
        url = os.getenv("TEST_DATABASE_URL", "")
        parsed = urlsplit(url.replace("postgresql+asyncpg://", "postgresql://", 1))
        if (os.getenv("ANAR_TEST_DATABASE_ISOLATED") != "1" or parsed.scheme != "postgresql"
                or parsed.hostname not in {"127.0.0.1", "localhost"} or not parsed.path.startswith("/anar_test_")):
            self.skipTest("Requires isolated local PostgreSQL")
        conn = await asyncpg.connect(_dsn(url))
        tx = conn.transaction()
        await tx.start()
        try:
            schema = "test_history_" + uuid.uuid4().hex
            await conn.execute(f'CREATE SCHEMA "{schema}"')
            await conn.execute(f'SET LOCAL search_path TO "{schema}", public')
            files = migration_files(MIGRATIONS_DIR)
            for path in files:
                if path.name.startswith("010_"):
                    break
                await conn.execute(path.read_text(encoding="utf-8"))
            user = await conn.fetchval("INSERT INTO users(first_name) VALUES('Synthetic') RETURNING id")
            admin = await conn.fetchval("INSERT INTO admin_users(username,password_hash,role) VALUES('synthetic','!','owner') RETURNING id")
            service = await conn.fetchval("SELECT id FROM services WHERE slug='accompaniment'")
            order, program = uuid.uuid4(), uuid.uuid4()
            await conn.execute("""INSERT INTO orders(id,client_id,service_id,service_version,amount_cents,currency,
                terms_version,idempotency_key,request_fingerprint) VALUES($1,$2,$3,1,100,'RUB','test','synthetic',$4)""",
                order, user, service, "a" * 64)
            await conn.execute("INSERT INTO programs(id,order_id,client_id,status) VALUES($1,$2,$3,'active')", program, order, user)
            stamp = datetime(2025, 1, 2, 3, 4, tzinfo=timezone.utc)
            for action, kind, obj in [("program.period.payment", "program", program), ("order.status", "order", order)]:
                await conn.execute("""INSERT INTO audit_log(admin_id,action,object_type,object_id,before_after,created_at)
                    VALUES($1,$2,$3,$4,'{"before":"unpaid","after":"paid"}'::jsonb,$5)""",
                    admin, action, kind, str(obj), stamp)
            migration = next(p for p in files if p.name.startswith("010_"))
            await conn.execute(migration.read_text(encoding="utf-8"))
            for table, column, obj, action in [("program_history", "program_id", program, "program.period.payment"),
                                               ("order_history", "order_id", order, "order.status")]:
                row = await conn.fetchrow(f"SELECT * FROM {table} WHERE {column}=$1", obj)
                self.assertEqual((row["event_type"], row["actor_admin_id"], row["created_at"]), (action, admin, stamp))
                self.assertIn('"after": "paid"', row["detail"])
            self.assertIsNone(await conn.fetchval("SELECT to_regclass('audit_log')"))
        finally:
            await tx.rollback()
            await conn.close()
