"""Chat2Task – FastAPI application entrypoint."""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import settings
from app.database import init_db
from app.routers import dashboard_router, health_router, tasks_router, webhook_router
from app.scheduler.engine import set_bot, start_scheduler, stop_scheduler
from app.telegram.bot import create_bot

# ── Logging ───────────────────────────────────────────────

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("chat2task")


# ── Lifespan ──────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown logic."""
    logger.info("Starting Chat2Task...")

    # Initialize database
    init_db()

    # Create Telegram bot
    bot, dp = create_bot()
    set_bot(bot)

    # Start scheduler
    start_scheduler()

    if settings.is_webhook_mode:
        # Set webhook
        webhook_url = f"{settings.WEBHOOK_URL.rstrip('/')}/webhook"
        await bot.set_webhook(
            url=webhook_url,
            secret_token=settings.WEBHOOK_SECRET,
        )
        logger.info("Webhook set: %s", webhook_url)
    else:
        # Start long polling in background
        logger.info("Starting long polling mode...")
        polling_task = asyncio.create_task(_start_polling(bot, dp))

    yield

    # Shutdown
    logger.info("Shutting down Chat2Task...")
    stop_scheduler()

    if settings.is_webhook_mode:
        await bot.delete_webhook()
    else:
        polling_task.cancel()

    await bot.session.close()


async def _start_polling(bot, dp):
    """Run aiogram polling in background."""
    try:
        await dp.start_polling(bot, handle_signals=False)
    except asyncio.CancelledError:
        pass
    except Exception as exc:
        logger.error("Polling error: %s", exc, exc_info=True)


# ── App ───────────────────────────────────────────────────

app = FastAPI(
    title="Chat2Task",
    description="Turn messy Telegram chats into reminders, summaries, and ready-to-send drafts.",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(health_router)
app.include_router(webhook_router)
app.include_router(tasks_router)
app.include_router(dashboard_router)


@app.get("/")
async def root():
    return {
        "name": "Chat2Task",
        "version": "0.1.0",
        "description": "Turn messy Telegram chats into reminders, summaries, and ready-to-send drafts.",
        "docs": "/docs",
    }
