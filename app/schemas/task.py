"""Task-related schemas for API and display."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    action_type: str
    title: str
    description: str | None = None
    status: str
    due_date: str | None = None
    due_time: str | None = None
    recurrence_pattern: str | None = None
    target_channel: str | None = None
    draft_content: str | None = None
    result_text: str | None = None
    confidence: float
    created_at: datetime
    updated_at: datetime


class TaskListOut(BaseModel):
    tasks: list[TaskOut]
    total: int


class TaskUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    due_date: str | None = None
    due_time: str | None = None
    status: str | None = None
