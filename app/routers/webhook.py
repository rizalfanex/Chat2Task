"""Telegram webhook endpoint."""

from __future__ import annotations

import logging

from aiogram.types import Update
from fastapi import APIRouter, Header, HTTPException, Request

from app.config import settings

router = APIRouter(tags=["webhook"])
logger = logging.getLogger(__name__)


@router.post("/webhook")
async def telegram_webhook(
    request: Request,
    x_telegram_bot_api_secret_token: str | None = Header(default=None),
) -> dict:
    """Receive Telegram webhook updates."""
    # Verify webhook secret if configured
    if settings.WEBHOOK_SECRET and settings.is_webhook_mode:
        if x_telegram_bot_api_secret_token != settings.WEBHOOK_SECRET:
            raise HTTPException(status_code=403, detail="Invalid secret token")

    from app.telegram.bot import get_bot, get_dispatcher

    bot = get_bot()
    dp = get_dispatcher()

    update_data = await request.json()
    update = Update.model_validate(update_data, context={"bot": bot})
    await dp.feed_update(bot=bot, update=update)
    return {"ok": True}
