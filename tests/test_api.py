"""Tests for the REST API endpoints."""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.database import Base, SessionLocal, engine
from app.routers.health import router as health_router
from app.routers.tasks import router as tasks_router


@pytest.fixture
def client():
    Base.metadata.create_all(bind=engine)

    test_app = FastAPI()
    test_app.include_router(health_router)
    test_app.include_router(tasks_router)

    with TestClient(test_app) as c:
        yield c


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["service"] == "chat2task"


def test_list_tasks_no_user(client):
    resp = client.get("/api/tasks/", params={"telegram_id": 99999})
    assert resp.status_code == 404


def test_task_lifecycle(client):
    from app.database import SessionLocal
    from app.models.user import User
    from app.schemas.action import ActionType, DetectedAction
    from app.services.task_service import TaskService
    from app.services.user_service import UserService

    db = SessionLocal()
    try:
        user_svc = UserService(db)
        user = user_svc.get_or_create(telegram_id=88888, first_name="API Test")

        task_svc = TaskService(db)
        ps = task_svc.create_parse_session(user.id, 88888, "test api")
        tasks = task_svc.create_tasks_from_actions(
            user.id, ps.id,
            [DetectedAction(action_type=ActionType.REMINDER, title="API Test Reminder")],
        )
        task_id = tasks[0].id
    finally:
        db.close()

    # List tasks
    resp = client.get("/api/tasks/", params={"telegram_id": 88888})
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1

    # Get task
    resp = client.get(f"/api/tasks/{task_id}")
    assert resp.status_code == 200
    assert resp.json()["title"] == "API Test Reminder"

    # Approve task
    resp = client.post(f"/api/tasks/{task_id}/approve")
    assert resp.status_code == 200
    assert resp.json()["status"] == "approved"

    # Cancel (should fail since already approved)
    resp = client.post(f"/api/tasks/{task_id}/cancel")
    assert resp.status_code == 200
    assert resp.json()["status"] == "cancelled"
