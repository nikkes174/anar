from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, MenuButtonWebApp, Message, WebAppInfo

from miniapp.config import CoreSettings


def _open_app_keyboard(settings: CoreSettings) -> InlineKeyboardMarkup:
    if not settings.miniapp_url.startswith("https://"):
        raise RuntimeError("MINIAPP_URL с HTTPS обязателен для Telegram Mini App")
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Открыть приложение", web_app=WebAppInfo(url=settings.miniapp_url))]])


async def run_bot(settings: CoreSettings | None = None, *, handle_signals: bool = True) -> None:
    configured = settings or CoreSettings.load()
    configured.validate_for_runtime()
    if not configured.telegram_bot_token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN не настроен")
    keyboard = _open_app_keyboard(configured)
    bot = Bot(configured.telegram_bot_token)
    dispatcher = Dispatcher()

    @dispatcher.message(CommandStart())
    async def start(message: Message) -> None:
        await message.answer(
            "Добро пожаловать. В Mini App можно посмотреть услуги, записаться на консультацию или оставить заявку на сопровождение. После оформления откроется личный кабинет. Не отправляйте в чат медицинские сведения. Приложение не является каналом экстренной медицинской помощи.",
            reply_markup=keyboard,
        )

    @dispatcher.message(F.text)
    async def guidance(message: Message) -> None:
        await message.answer("Для услуг, записи и личного кабинета откройте Mini App кнопкой ниже.", reply_markup=keyboard)

    try:
        await bot.set_chat_menu_button(menu_button=MenuButtonWebApp(text="Открыть приложение", web_app=WebAppInfo(url=configured.miniapp_url)))
        await dispatcher.start_polling(bot, allowed_updates=dispatcher.resolve_used_update_types(), handle_signals=handle_signals)
    finally:
        await bot.session.close()


def main() -> None:
    logging.basicConfig(level="INFO")
    asyncio.run(run_bot())


if __name__ == "__main__":
    main()
