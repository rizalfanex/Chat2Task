"""User-related schemas."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class UserPreferences(BaseModel):
    preferred_language: str = "auto"
    timezone: str = "Asia/Jakarta"
    default_reminder_hour: int = 9
    draft_style: str = "concise"
    summary_style: str = "concise"


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    telegram_id: int
    username: str | None = None
    first_name: str | None = None
    preferences: UserPreferences
