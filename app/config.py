"""Application settings loaded from environment variables."""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Telegram
    TELEGRAM_BOT_TOKEN: str = ""
    WEBHOOK_URL: str = ""
    WEBHOOK_SECRET: str = "change-me-in-production"

    # LLM
    LLM_BASE_URL: str = "https://integrate.api.nvidia.com/v1"
    LLM_API_KEY: str = ""
    LLM_MODEL: str = "meta/llama-3.1-8b-instruct"
    LLM_TIMEOUT: int = 30
    LLM_MAX_RETRIES: int = 2
    LLM_TEMPERATURE: float = 0.1

    # Database
    DATABASE_URL: str = "sqlite:///./chat2task.db"

    # Scheduler
    DEFAULT_TIMEZONE: str = "Asia/Jakarta"
    DEFAULT_REMINDER_HOUR: int = 9

    # Voice / STT
    STT_BASE_URL: str = ""  # Whisper-compatible endpoint; blank = use LLM_BASE_URL
    STT_API_KEY: str = ""   # blank = use LLM_API_KEY
    STT_MODEL: str = "whisper-1"

    # Google Calendar
    GOOGLE_CALENDAR_ENABLED: bool = False
    GOOGLE_CREDENTIALS_FILE: str = "credentials.json"
    GOOGLE_TOKEN_FILE: str = "token.json"

    # Notion
    NOTION_ENABLED: bool = False
    NOTION_API_KEY: str = ""
    NOTION_DATABASE_ID: str = ""

    # App
    LOG_LEVEL: str = "INFO"
    APP_ENV: str = "development"

    @property
    def is_webhook_mode(self) -> bool:
        return bool(self.WEBHOOK_URL)


settings = Settings()
