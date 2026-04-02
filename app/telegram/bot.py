"""Bot and Dispatcher factory."""

from __future__ import annotations

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from app.config import settings
from app.telegram.handlers import register_all_handlers

_bot: Bot | None = None
_dp: Dispatcher | None = None


def create_bot() -> tuple[Bot, Dispatcher]:
    """Create and configure the Bot and Dispatcher singletons."""
    global _bot, _dp

    _bot = Bot(
        token=settings.TELEGRAM_BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.MARKDOWN),
    )
    _dp = Dispatcher()
    register_all_handlers(_dp)
    return _bot, _dp


def get_bot() -> Bot:
    if _bot is None:
        raise RuntimeError("Bot not initialized. Call create_bot() first.")
    return _bot


def get_dispatcher() -> Dispatcher:
    if _dp is None:
        raise RuntimeError("Dispatcher not initialized. Call create_bot() first.")
    return _dp
