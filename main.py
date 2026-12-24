"""Local single-terminal entry point for the API, bot and worker."""

from __future__ import annotations

import asyncio
import logging
import os

import asyncpg
import uvicorn

from miniapp.api import create_app
from miniapp.bot import run_bot
from miniapp.config import PROJECT_ROOT, CoreSettings, _dotenv_values
from miniapp.migrate import _dsn, apply_migrations
from miniapp.worker import run_worker


async def run() -> None:
    for key, value in _dotenv_values(PROJECT_ROOT / ".env").items():
        os.environ.setdefault(key, value)
    settings = CoreSettings.load()
    settings.validate_for_runtime()
    if not settings.database_url:
        raise RuntimeError("Укажите MINIAPP_DATABASE_URL в .env")
    if not settings.telegram_bot_token:
        raise RuntimeError("Укажите TELEGRAM_BOT_TOKEN в .env")
    if not settings.miniapp_url.startswith("https://"):
        raise RuntimeError("Для Telegram-бота укажите HTTPS MINIAPP_URL в .env")

    print("PostgreSQL: проверка подключения", flush=True)
    connection = await asyncpg.connect(_dsn(settings.database_url), timeout=10)
    try:
        await connection.fetchval("SELECT 1")
    finally:
        await connection.close()
    print("PostgreSQL: подключено", flush=True)

    applied = await apply_migrations(settings.database_url)
    print(f"SQL-миграции: актуальны ({len(applied)} новых)", flush=True)

    server = uvicorn.Server(uvicorn.Config(create_app(settings), host="127.0.0.1", port=8000, log_level="info"))
    tasks = {
        "API": asyncio.create_task(server.serve(), name="api"),
        "Telegram-бот": asyncio.create_task(run_bot(settings, handle_signals=False), name="bot"),
        "Worker": asyncio.create_task(run_worker(settings), name="worker"),
    }
    print("API: запуск на http://127.0.0.1:8000", flush=True)
    print("Telegram-бот: запуск", flush=True)
    print("Worker: запуск", flush=True)
    print("Mini App: http://127.0.0.1:8000/miniapp/", flush=True)
    print("Админка: http://127.0.0.1:8000/admin/", flush=True)
    try:
        done, _ = await asyncio.wait(tasks.values(), return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()
        if tasks["API"] in done and server.should_exit:
            return
        label = next(label for label, task in tasks.items() if task in done)
        raise RuntimeError(f"{label} завершился раньше остальных компонентов")
    finally:
        print("Остановка компонентов…", flush=True)
        server.should_exit = True
        for task in tasks.values():
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks.values(), return_exceptions=True)
        print("Все компоненты остановлены", flush=True)


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
