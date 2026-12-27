"""Single-process entry point for the API, bot and worker."""

from __future__ import annotations

import asyncio
import logging
import os
import signal
import threading
from contextlib import contextmanager

import asyncpg
import uvicorn

from miniapp.api import create_app
from miniapp.bot import run_bot
from miniapp.config import PROJECT_ROOT, CoreSettings, _dotenv_values
from miniapp.migrate import _dsn, apply_migrations
from miniapp.worker import run_worker


def listen_address() -> tuple[str, int]:
    host = os.environ.get("APP_HOST", "127.0.0.1").strip() or "127.0.0.1"
    try:
        port = int(os.environ.get("APP_PORT", "1488"))
    except ValueError as error:
        raise ValueError("APP_PORT должен быть целым числом") from error
    if not 1 <= port <= 65535:
        raise ValueError("APP_PORT должен быть в диапазоне 1..65535")
    return host, port


class ManagedServer(uvicorn.Server):
    @contextmanager
    def capture_signals(self):
        # The parent coordinates shutdown of all three components.
        yield


@contextmanager
def shutdown_signals(stop: asyncio.Event):
    if threading.current_thread() is not threading.main_thread():
        yield
        return
    loop = asyncio.get_running_loop()
    previous = {}
    try:
        for sig in (signal.SIGINT, signal.SIGTERM):
            previous[sig] = signal.signal(sig, lambda *_: loop.call_soon_threadsafe(stop.set))
        yield
    finally:
        for sig, handler in previous.items():
            signal.signal(sig, handler)


async def serve_components(settings: CoreSettings) -> None:
    host, port = listen_address()
    server = ManagedServer(uvicorn.Config(create_app(settings), host=host, port=port,
                                         log_level="info", timeout_graceful_shutdown=20))
    stop = asyncio.Event()
    with shutdown_signals(stop):
        tasks = {
            "API": asyncio.create_task(server.serve(), name="api"),
            "Telegram-бот": asyncio.create_task(run_bot(settings, handle_signals=False), name="bot"),
            "Worker": asyncio.create_task(run_worker(settings), name="worker"),
        }
        stopping = asyncio.create_task(stop.wait(), name="shutdown")
        display_host = "127.0.0.1" if host == "0.0.0.0" else host
        if ":" in display_host:
            display_host = f"[{display_host}]"
        address = f"http://{display_host}:{port}"
        print(f"API: запуск на {address}", flush=True)
        print("Telegram-бот: запуск", flush=True)
        print("Worker: запуск", flush=True)
        print(f"Mini App: {address}/miniapp/", flush=True)
        print(f"Админка: {address}/admin/", flush=True)
        try:
            done, _ = await asyncio.wait([*tasks.values(), stopping], return_when=asyncio.FIRST_COMPLETED)
            if stopping not in done:
                for label, task in tasks.items():
                    if task in done:
                        task.result()
                        raise RuntimeError(f"{label} завершился раньше остальных компонентов")
        finally:
            print("Остановка компонентов…", flush=True)
            server.should_exit = True
            stopping.cancel()
            for label, task in tasks.items():
                if label != "API" and not task.done():
                    task.cancel()
            try:
                await asyncio.wait_for(asyncio.gather(*tasks.values(), stopping, return_exceptions=True), timeout=25)
            except TimeoutError:
                logging.warning("Превышено время ожидания остановки компонентов")
            print("Все компоненты остановлены", flush=True)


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

    await serve_components(settings)


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
