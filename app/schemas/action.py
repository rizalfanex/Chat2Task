"""Core action schema – the heart of the parsing pipeline."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class ActionType(str, Enum):
    REMINDER = "reminder"
    RECURRING_REMINDER = "recurring_reminder"
    SUMMARY = "summary"
    DRAFT = "draft"


class DetectedAction(BaseModel):
    """Single action extracted from a user message by the LLM parser."""

    action_type: ActionType
    title: str = Field(..., max_length=500)
    description: str | None = None
    original_text: str = ""

    # Scheduling
    due_date: str | None = None  # YYYY-MM-DD
    due_time: str | None = None  # HH:MM
    recurrence: str | None = None  # daily | weekly | weekdays | monthly | custom

    # Draft-specific
    target_channel: str | None = None
    draft_content: str | None = None

    # Metadata
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)
    needs_clarification: bool = False
    clarification_question: str | None = None


class ParseResult(BaseModel):
    """Result of parsing a user message into structured actions."""

    actions: list[DetectedAction] = Field(default_factory=list)
    raw_response: str | None = None
    error: str | None = None

    @property
    def has_actions(self) -> bool:
        return len(self.actions) > 0

    @property
    def action_count(self) -> int:
        return len(self.actions)
