"""Tests for new features: voice, conversation, Google Calendar, Notion, dashboard."""

from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

# ── Conversation Manager ──────────────────────────────────


def test_conversation_manager_idle():
    from app.services.conversation import ConversationManager, ConversationPhase

    mgr = ConversationManager()
    state = mgr.get(12345)
    assert state.phase == ConversationPhase.IDLE
    assert not mgr.is_awaiting(12345)


def test_conversation_manager_awaiting_setting():
    from app.services.conversation import ConversationManager, ConversationPhase

    mgr = ConversationManager()
    mgr.set_awaiting_setting(12345, "timezone")
    state = mgr.get(12345)
    assert state.phase == ConversationPhase.AWAITING_SETTING
    assert state.setting_key == "timezone"
    assert mgr.is_awaiting(12345)


def test_conversation_manager_awaiting_clarification():
    from app.services.conversation import ConversationManager, ConversationPhase

    mgr = ConversationManager()
    mgr.set_awaiting_clarification(
        telegram_id=12345,
        pending_actions=[{"title": "test"}],
        clarification_index=0,
        original_message="do something",
    )
    state = mgr.get(12345)
    assert state.phase == ConversationPhase.AWAITING_CLARIFICATION
    assert len(state.pending_actions) == 1
    assert state.original_message == "do something"


def test_conversation_manager_clear():
    from app.services.conversation import ConversationManager, ConversationPhase

    mgr = ConversationManager()
    mgr.set_awaiting_setting(12345, "language")
    mgr.clear(12345)
    state = mgr.get(12345)
    assert state.phase == ConversationPhase.IDLE


def test_conversation_manager_expiry():
    import time
    from app.services.conversation import ConversationManager, ConversationPhase, ConversationState

    mgr = ConversationManager()
    state = ConversationState(
        phase=ConversationPhase.AWAITING_SETTING,
        setting_key="timezone",
    )
    state.created_at = time.time() - 400  # expired (TTL=300)
    mgr.set(12345, state)
    # Override created_at back to expired
    mgr._states[12345].created_at = time.time() - 400

    result = mgr.get(12345)
    assert result.phase == ConversationPhase.IDLE


# ── Google Calendar Service ───────────────────────────────


def test_gcal_service_disabled():
    """When GOOGLE_CALENDAR_ENABLED is False, is_available returns False."""
    from app.services.gcal_service import GoogleCalendarService

    svc = GoogleCalendarService()
    # Default config has it disabled
    assert not svc.is_available()


def test_gcal_create_event_returns_none_when_disabled():
    from datetime import datetime
    from app.services.gcal_service import GoogleCalendarService

    svc = GoogleCalendarService()
    result = svc.create_event("Test", datetime.now())
    assert result is None


# ── Notion Service ────────────────────────────────────────


def test_notion_service_disabled():
    """When NOTION_ENABLED is False, is_available returns False."""
    from app.services.notion_service import NotionService

    svc = NotionService()
    assert not svc.is_available()


def test_notion_create_page_returns_none_when_disabled():
    from app.services.notion_service import NotionService

    svc = NotionService()
    result = svc.create_task_page("Test", "reminder")
    assert result is None


def test_notion_status_mapping():
    from app.services.notion_service import NotionService

    svc = NotionService()
    assert svc.STATUS_MAP["completed"] == "Done"
    assert svc.STATUS_MAP["pending_approval"] == "To Do"
    assert svc.STATUS_MAP["cancelled"] == "Cancelled"


# ── Voice Service ─────────────────────────────────────────


def test_voice_transcriber_init():
    """VoiceTranscriber initializes with config."""
    from app.services.voice_service import VoiceTranscriber

    vt = VoiceTranscriber()
    assert vt.url.endswith("/audio/transcriptions")
    assert vt.model == "whisper-1"


@pytest.mark.asyncio
async def test_voice_transcriber_file_not_found():
    from app.services.voice_service import VoiceTranscriber

    vt = VoiceTranscriber()
    with pytest.raises(FileNotFoundError):
        await vt.transcribe_file("/nonexistent/file.ogg")


# ── Dashboard Routes ──────────────────────────────────────


@pytest.fixture
def dashboard_client():
    """Create a test client for dashboard routes."""
    from fastapi.testclient import TestClient
    from app.main import app
    from app.database import init_db
    init_db()
    return TestClient(app)


def test_dashboard_home(dashboard_client):
    resp = dashboard_client.get("/dashboard")
    assert resp.status_code == 200
    assert "Chat2Task" in resp.text


def test_dashboard_tasks_page(dashboard_client):
    resp = dashboard_client.get("/dashboard/tasks")
    assert resp.status_code == 200
    assert "All Tasks" in resp.text


def test_dashboard_tasks_filter(dashboard_client):
    resp = dashboard_client.get("/dashboard/tasks?status=completed")
    assert resp.status_code == 200
    assert "completed" in resp.text


# ── Group Chat Helpers ────────────────────────────────────


def test_is_group_chat():
    from app.telegram.handlers.message import _is_group_chat

    msg = MagicMock()
    msg.chat.type = "group"
    assert _is_group_chat(msg) is True

    msg.chat.type = "private"
    assert _is_group_chat(msg) is False

    msg.chat.type = "supergroup"
    assert _is_group_chat(msg) is True
