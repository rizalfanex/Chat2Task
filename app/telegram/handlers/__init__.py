"""Register all Telegram handlers on the dispatcher."""

from __future__ import annotations

from aiogram import Dispatcher

from app.telegram.handlers.callback import register_callback_handlers
from app.telegram.handlers.commands import register_command_handlers
from app.telegram.handlers.message import register_message_handlers


def register_all_handlers(dp: Dispatcher) -> None:
    register_command_handlers(dp)
    register_callback_handlers(dp)
    register_message_handlers(dp)  # Must be last (catch-all)
