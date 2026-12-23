from __future__ import annotations

import asyncio
import os

import asyncpg
from werkzeug.security import generate_password_hash

from miniapp.config import CoreSettings
from miniapp.migrate import _dsn


async def main() -> int:
    settings = CoreSettings.load()
    username = os.getenv("MINIAPP_ADMIN_USERNAME", "").strip()
    password = os.getenv("MINIAPP_ADMIN_PASSWORD", "")
    if not settings.database_url:
        raise SystemExit("MINIAPP_DATABASE_URL не настроен")
    if not 3 <= len(username) <= 64 or len(password) < 15:
        raise SystemExit("Укажите MINIAPP_ADMIN_USERNAME и пароль MINIAPP_ADMIN_PASSWORD не короче 15 символов в защищённом окружении")
    connection = await asyncpg.connect(_dsn(settings.database_url))
    try:
        existing = await connection.fetchval("SELECT id FROM admin_users WHERE lower(username)=lower($1)", username)
        if existing is not None:
            raise SystemExit("Администратор с таким логином уже существует; пароль не изменён")
        await connection.execute("INSERT INTO admin_users(username,password_hash,role,is_active) VALUES($1,$2,'owner',TRUE)",
                                 username, generate_password_hash(password))
    finally:
        await connection.close()
    print("Создана первая owner-сессия. Удалите MINIAPP_ADMIN_PASSWORD из окружения.")
    return 0


if __name__ == "__main__":
    asyncio.run(main())
