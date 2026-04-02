"""Shared test fixtures."""

from __future__ import annotations

import os

os.environ["DATABASE_URL"] = "sqlite:///./test_chat2task.db"
os.environ["TELEGRAM_BOT_TOKEN"] = "test:token"
os.environ["LLM_API_KEY"] = "test-key"
os.environ["LLM_BASE_URL"] = "http://localhost:9999"
os.environ["APP_ENV"] = "test"

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base

# Import all models so metadata is populated
from app.models import User, Task, ParseSession, Reminder, ActionLog  # noqa: F401

_TEST_DB = "./test_chat2task.db"
_test_engine = create_engine(f"sqlite:///{_TEST_DB}", connect_args={"check_same_thread": False})


@pytest.fixture(scope="session", autouse=True)
def _setup_db():
    Base.metadata.create_all(bind=_test_engine)
    yield
    Base.metadata.drop_all(bind=_test_engine)
    _test_engine.dispose()
    try:
        if os.path.exists(_TEST_DB):
            os.remove(_TEST_DB)
    except OSError:
        pass  # Windows file lock; cleaned up next run


@pytest.fixture
def db_session():
    session = sessionmaker(bind=_test_engine)()
    yield session
    session.rollback()
    session.close()
