"""Conversation state manager for multi-turn clarification flows."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

logger = logging.getLogger(__name__)

# TTL for pending states (5 minutes)
STATE_TTL = 300


class ConversationPhase(str, Enum):
    IDLE = "idle"
    AWAITING_CLARIFICATION = "awaiting_clarification"
    AWAITING_SETTING = "awaiting_setting"


@dataclass
class ConversationState:
    phase: ConversationPhase = ConversationPhase.IDLE
    pending_actions: list[dict[str, Any]] = field(default_factory=list)
    parse_session_id: int | None = None
    clarification_index: int = 0  # Which action needs clarification
    setting_key: str | None = None  # Which setting is being updated
    original_message: str = ""
    created_at: float = field(default_factory=time.time)

    @property
    def is_expired(self) -> bool:
        return time.time() - self.created_at > STATE_TTL


class ConversationManager:
    """In-memory conversation state per user (keyed by telegram_id)."""

    def __init__(self) -> None:
        self._states: dict[int, ConversationState] = {}

    def get(self, telegram_id: int) -> ConversationState:
        state = self._states.get(telegram_id)
        if state and state.is_expired:
            self.clear(telegram_id)
            return ConversationState()
        return state or ConversationState()

    def set(self, telegram_id: int, state: ConversationState) -> None:
        state.created_at = time.time()
        self._states[telegram_id] = state

    def clear(self, telegram_id: int) -> None:
        self._states.pop(telegram_id, None)

    def set_awaiting_clarification(
        self,
        telegram_id: int,
        pending_actions: list[dict],
        clarification_index: int,
        parse_session_id: int | None = None,
        original_message: str = "",
    ) -> None:
        self.set(telegram_id, ConversationState(
            phase=ConversationPhase.AWAITING_CLARIFICATION,
            pending_actions=pending_actions,
            clarification_index=clarification_index,
            parse_session_id=parse_session_id,
            original_message=original_message,
        ))

    def set_awaiting_setting(self, telegram_id: int, setting_key: str) -> None:
        self.set(telegram_id, ConversationState(
            phase=ConversationPhase.AWAITING_SETTING,
            setting_key=setting_key,
        ))

    def is_awaiting(self, telegram_id: int) -> bool:
        state = self.get(telegram_id)
        return state.phase != ConversationPhase.IDLE


# Singleton
conversation_manager = ConversationManager()
