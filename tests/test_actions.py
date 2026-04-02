"""Tests for action schema validation and task service."""

from __future__ import annotations

import pytest

from app.schemas.action import ActionType, DetectedAction


def test_action_types():
    assert ActionType.REMINDER == "reminder"
    assert ActionType.RECURRING_REMINDER == "recurring_reminder"
    assert ActionType.SUMMARY == "summary"
    assert ActionType.DRAFT == "draft"


def test_detected_action_minimal():
    action = DetectedAction(action_type=ActionType.REMINDER, title="Pay bills")
    assert action.title == "Pay bills"
    assert action.confidence == 0.8  # default
    assert action.needs_clarification is False


def test_detected_action_full():
    action = DetectedAction(
        action_type=ActionType.DRAFT,
        title="Draft message to team",
        description="Weekly update about project status",
        original_text="bikin draft WA ke tim",
        target_channel="Team WhatsApp",
        draft_content="Hi team, here's the weekly update...",
        confidence=0.95,
    )
    assert action.target_channel == "Team WhatsApp"
    assert action.draft_content is not None


def test_detected_action_with_clarification():
    action = DetectedAction(
        action_type=ActionType.REMINDER,
        title="Remind about meeting",
        needs_clarification=True,
        clarification_question="What date should I set the reminder for?",
        confidence=0.5,
    )
    assert action.needs_clarification is True
    assert action.clarification_question is not None


def test_task_service_create(db_session):
    from app.models.user import User
    from app.services.task_service import TaskService

    # Create a user first
    user = User(telegram_id=12345, first_name="Test")
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    svc = TaskService(db_session)
    session = svc.create_parse_session(
        user_id=user.id,
        chat_id=12345,
        message_text="test message",
    )

    actions = [
        DetectedAction(action_type=ActionType.REMINDER, title="Test reminder", confidence=0.9),
    ]
    tasks = svc.create_tasks_from_actions(user.id, session.id, actions)
    assert len(tasks) == 1
    assert tasks[0].status == "pending_approval"
    assert tasks[0].action_type == "reminder"


def test_task_service_approve(db_session):
    from app.models.user import User
    from app.services.task_service import TaskService

    user = User(telegram_id=12346, first_name="Test2")
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    svc = TaskService(db_session)
    session = svc.create_parse_session(user.id, 12346, "test")
    actions = [DetectedAction(action_type=ActionType.SUMMARY, title="Summarize", confidence=0.85)]
    tasks = svc.create_tasks_from_actions(user.id, session.id, actions)

    task = svc.approve_task(tasks[0].id)
    assert task is not None
    assert task.status == "approved"


def test_task_service_cancel(db_session):
    from app.models.user import User
    from app.services.task_service import TaskService

    user = User(telegram_id=12347, first_name="Test3")
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    svc = TaskService(db_session)
    session = svc.create_parse_session(user.id, 12347, "test")
    actions = [DetectedAction(action_type=ActionType.DRAFT, title="Draft", confidence=0.8)]
    tasks = svc.create_tasks_from_actions(user.id, session.id, actions)

    task = svc.cancel_task(tasks[0].id)
    assert task is not None
    assert task.status == "cancelled"

    # Cannot approve a cancelled task
    result = svc.approve_task(tasks[0].id)
    assert result is None
