from __future__ import annotations

import asyncio
import contextlib
import io
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from miniapp import bot as telegram_bot, worker
import main as launcher


class LocalLauncherTestCase(unittest.IsolatedAsyncioTestCase):
    def settings(self) -> SimpleNamespace:
        return SimpleNamespace(
            database_url="postgresql+asyncpg://test:test@127.0.0.1/test",
            telegram_bot_token="123:test",
            miniapp_url="https://example.test/miniapp/",
            validate_for_runtime=Mock(),
        )

    async def test_checks_database_then_migrates_and_stops_components(self) -> None:
        settings = self.settings()
        order: list[str] = []
        connection = SimpleNamespace(
            fetchval=AsyncMock(side_effect=lambda statement: order.append("check") or 1),
            close=AsyncMock(),
        )

        async def migrate(_url: str) -> list[str]:
            order.append("migrate")
            return ["001_initial.sql"]

        async def serve() -> None:
            handler = launcher.signal.getsignal(launcher.signal.SIGTERM)
            handler(launcher.signal.SIGTERM, None)
            while not server.should_exit:
                await asyncio.sleep(0)

        async def wait_until_cancelled(*_args: object, **_kwargs: object) -> None:
            await asyncio.Event().wait()

        server = SimpleNamespace(should_exit=False, serve=AsyncMock(side_effect=serve))
        with (
            patch.dict(launcher.os.environ, {"ANAR_LAUNCHER_TEST_OVERRIDE": "from-process"}, clear=True),
            patch.object(launcher, "_dotenv_values", return_value={
                "ANAR_LAUNCHER_TEST_OVERRIDE": "from-dotenv",
                "ANAR_LAUNCHER_TEST_NEW": "from-dotenv",
            }),
            patch.object(launcher.CoreSettings, "load", return_value=settings) as load,
            patch.object(launcher.asyncpg, "connect", new_callable=AsyncMock, return_value=connection),
            patch.object(launcher, "apply_migrations", new_callable=AsyncMock, side_effect=migrate) as migrations,
            patch.object(launcher, "create_app", return_value=object()),
            patch.object(launcher.uvicorn, "Config") as config,
            patch.object(launcher, "ManagedServer", return_value=server),
            patch.object(launcher, "run_bot", new_callable=AsyncMock, side_effect=wait_until_cancelled) as bot,
            patch.object(launcher, "run_worker", new_callable=AsyncMock, side_effect=wait_until_cancelled) as worker_task,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            await launcher.run()
            self.assertEqual(launcher.os.environ["ANAR_LAUNCHER_TEST_OVERRIDE"], "from-process")
            self.assertEqual(launcher.os.environ["ANAR_LAUNCHER_TEST_NEW"], "from-dotenv")

        load.assert_called_once_with()
        settings.validate_for_runtime.assert_called_once_with()
        self.assertEqual(order, ["check", "migrate"])
        connection.fetchval.assert_awaited_once_with("SELECT 1")
        connection.close.assert_awaited_once()
        migrations.assert_awaited_once_with(settings.database_url)
        self.assertEqual(config.call_args.kwargs["port"], 1488)
        self.assertEqual(config.call_args.kwargs["host"], "127.0.0.1")
        server.serve.assert_awaited_once()
        bot.assert_awaited_once_with(settings, handle_signals=False)
        worker_task.assert_awaited_once_with(settings)
        self.assertTrue(server.should_exit)

    def test_listen_address_defaults_and_overrides(self) -> None:
        with patch.dict(launcher.os.environ, {}, clear=True):
            self.assertEqual(launcher.listen_address(), ("127.0.0.1", 1488))
        with patch.dict(launcher.os.environ, {"APP_HOST": "0.0.0.0", "APP_PORT": "8123"}, clear=True):
            self.assertEqual(launcher.listen_address(), ("0.0.0.0", 8123))
        for value in ("invalid", "0", "65536"):
            with self.subTest(port=value), patch.dict(launcher.os.environ, {"APP_PORT": value}, clear=True):
                with self.assertRaises(ValueError):
                    launcher.listen_address()

    async def test_component_failure_stops_the_other_components(self) -> None:
        stopped = []
        async def serve() -> None:
            while not server.should_exit:
                await asyncio.sleep(0)
            stopped.append("api")
        async def bot(*_args: object, **_kwargs: object) -> None:
            try:
                await asyncio.Event().wait()
            finally:
                stopped.append("bot")
        async def worker(*_args: object) -> None:
            await asyncio.sleep(0)
            raise RuntimeError("worker failed")
        server = SimpleNamespace(should_exit=False, serve=serve)
        with (
            patch.object(launcher, "create_app", return_value=object()),
            patch.object(launcher.uvicorn, "Config"),
            patch.object(launcher, "ManagedServer", return_value=server),
            patch.object(launcher, "run_bot", side_effect=bot),
            patch.object(launcher, "run_worker", side_effect=worker),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            with self.assertRaisesRegex(RuntimeError, "worker failed"):
                await launcher.serve_components(self.settings())
        self.assertCountEqual(stopped, ["api", "bot"])

    async def test_database_failure_does_not_start_services_or_migrations(self) -> None:
        settings = self.settings()
        with (
            patch.object(launcher, "_dotenv_values", return_value={}),
            patch.object(launcher.CoreSettings, "load", return_value=settings),
            patch.object(launcher.asyncpg, "connect", new_callable=AsyncMock, side_effect=OSError("database offline")),
            patch.object(launcher, "apply_migrations", new_callable=AsyncMock) as migrations,
            patch.object(launcher, "create_app") as app,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            with self.assertRaises(OSError):
                await launcher.run()

        migrations.assert_not_awaited()
        app.assert_not_called()


class BotStartupTestCase(unittest.IsolatedAsyncioTestCase):
    async def test_closes_session_when_menu_setup_fails(self) -> None:
        settings = SimpleNamespace(
            telegram_bot_token="123:test",
            miniapp_url="https://example.test/miniapp/",
            validate_for_runtime=Mock(),
        )
        bot = SimpleNamespace(
            set_chat_menu_button=AsyncMock(side_effect=RuntimeError("Telegram unavailable")),
            session=SimpleNamespace(close=AsyncMock()),
        )
        with patch.object(telegram_bot, "Bot", return_value=bot):
            with self.assertRaisesRegex(RuntimeError, "Telegram unavailable"):
                await telegram_bot.run_bot(settings, handle_signals=False)
        bot.session.close.assert_awaited_once()


class WorkerReconnectTestCase(unittest.IsolatedAsyncioTestCase):
    async def test_transient_database_error_retries_and_closes_resources(self) -> None:
        settings = SimpleNamespace(
            database_url="postgresql+asyncpg://test:test@127.0.0.1/test",
            telegram_bot_token="123:test",
            clinic_timezone="Europe/Moscow",
            validate_for_runtime=Mock(),
        )
        engine = SimpleNamespace(dispose=AsyncMock())
        bot = SimpleNamespace(session=SimpleNamespace(close=AsyncMock()))

        with (
            patch.object(worker, "create_engine", return_value=engine),
            patch.object(worker, "create_session_factory", return_value=object()),
            patch.object(worker, "Bot", return_value=bot),
            patch.object(worker, "expire_due_programs", new_callable=AsyncMock, side_effect=[OSError("database temporarily unavailable"), 0]) as expire,
            patch.object(worker, "claim_job", new_callable=AsyncMock, side_effect=asyncio.CancelledError) as claim,
            patch.object(worker.asyncio, "sleep", new_callable=AsyncMock) as sleep,
        ):
            with self.assertRaises(asyncio.CancelledError):
                await worker.run_worker(settings)

        self.assertEqual(expire.await_count, 2)
        claim.assert_awaited_once()
        sleep.assert_awaited()
        bot.session.close.assert_awaited_once()
        engine.dispose.assert_awaited_once()
