"""Tests for the LLM task parser."""

from __future__ import annotations

import json

import pytest

from app.llm.parser import TaskParser
from app.schemas.action import ActionType, DetectedAction, ParseResult


class FakeLLMProvider:
    """Fake LLM provider that returns pre-set responses."""

    def __init__(self, response: str):
        self.response = response
        self.calls = []

    async def chat(self, messages, temperature=0.1, max_tokens=2048):
        self.calls.append(messages)
        return self.response

    async def close(self):
        pass


@pytest.mark.asyncio
async def test_parse_single_reminder():
    response = json.dumps([
        {
            "action_type": "reminder",
            "title": "Bayar listrik",
            "original_text": "besok ingetin saya bayar listrik",
            "due_date": "2025-01-02",
            "due_time": None,
            "confidence": 0.95,
        }
    ])
    provider = FakeLLMProvider(response)
    parser = TaskParser(provider)
    result = await parser.parse("besok ingetin saya bayar listrik")

    assert result.has_actions
    assert result.action_count == 1
    assert result.actions[0].action_type == ActionType.REMINDER
    assert result.actions[0].title == "Bayar listrik"
    assert result.actions[0].confidence == 0.95


@pytest.mark.asyncio
async def test_parse_multiple_actions():
    response = json.dumps([
        {
            "action_type": "reminder",
            "title": "Bayar listrik",
            "original_text": "besok ingetin saya bayar listrik",
            "due_date": "2025-01-02",
            "confidence": 0.9,
        },
        {
            "action_type": "summary",
            "title": "Rangkum meeting",
            "original_text": "rangkum meeting ini",
            "confidence": 0.85,
        },
        {
            "action_type": "draft",
            "title": "Draft WA ke tim",
            "original_text": "bikin draft WA ke tim",
            "target_channel": "Tim (WhatsApp)",
            "draft_content": "Halo tim, berikut update...",
            "confidence": 0.88,
        },
    ])
    provider = FakeLLMProvider(response)
    parser = TaskParser(provider)
    result = await parser.parse(
        "besok ingetin saya bayar listrik, rangkum meeting ini, terus bikin draft WA ke tim"
    )

    assert result.action_count == 3
    assert result.actions[0].action_type == ActionType.REMINDER
    assert result.actions[1].action_type == ActionType.SUMMARY
    assert result.actions[2].action_type == ActionType.DRAFT
    assert result.actions[2].target_channel == "Tim (WhatsApp)"


@pytest.mark.asyncio
async def test_parse_empty_message():
    provider = FakeLLMProvider("[]")
    parser = TaskParser(provider)
    result = await parser.parse("hello")

    assert not result.has_actions
    assert result.action_count == 0


@pytest.mark.asyncio
async def test_parse_malformed_json():
    provider = FakeLLMProvider("This is not JSON at all")
    parser = TaskParser(provider)
    result = await parser.parse("remind me to do something")

    # Should not crash, returns empty or whatever fallback finds
    assert result.error is None  # Parsing succeeded but no valid actions


@pytest.mark.asyncio
async def test_parse_with_markdown_fences():
    response = '```json\n[{"action_type": "reminder", "title": "Test", "confidence": 0.9}]\n```'
    provider = FakeLLMProvider(response)
    parser = TaskParser(provider)
    result = await parser.parse("remind me test")

    assert result.has_actions
    assert result.actions[0].title == "Test"


@pytest.mark.asyncio
async def test_parse_recurring_reminder():
    response = json.dumps([
        {
            "action_type": "recurring_reminder",
            "title": "Submit weekly report",
            "original_text": "every monday remind me to submit report",
            "recurrence": "weekly",
            "confidence": 0.92,
        }
    ])
    provider = FakeLLMProvider(response)
    parser = TaskParser(provider)
    result = await parser.parse("every monday remind me to submit report")

    assert result.actions[0].action_type == ActionType.RECURRING_REMINDER
    assert result.actions[0].recurrence == "weekly"


@pytest.mark.asyncio
async def test_parse_llm_error():
    class ErrorProvider:
        async def chat(self, *args, **kwargs):
            raise RuntimeError("API down")

        async def close(self):
            pass

    parser = TaskParser(ErrorProvider())
    result = await parser.parse("remind me something")

    assert result.error is not None
    assert "API down" in result.error


def test_detected_action_validation():
    action = DetectedAction(
        action_type=ActionType.REMINDER,
        title="Test reminder",
        due_date="2025-06-01",
        due_time="14:00",
        confidence=0.9,
    )
    assert action.action_type == ActionType.REMINDER
    assert action.due_date == "2025-06-01"


def test_detected_action_invalid_confidence():
    with pytest.raises(Exception):
        DetectedAction(
            action_type=ActionType.REMINDER,
            title="Test",
            confidence=1.5,  # Out of range
        )
