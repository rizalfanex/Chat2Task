"""Task parser – extracts structured actions from user messages via LLM."""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timedelta

from app.llm.prompts import TASK_EXTRACTION_SYSTEM, TASK_EXTRACTION_USER
from app.llm.provider import LLMProvider
from app.schemas.action import DetectedAction, ParseResult

logger = logging.getLogger(__name__)


class TaskParser:
    """Parses natural-language messages into structured DetectedAction objects."""

    def __init__(self, provider: LLMProvider) -> None:
        self.provider = provider

    async def parse(self, message: str, timezone: str = "Asia/Jakarta") -> ParseResult:
        now = datetime.now()
        tomorrow = now + timedelta(days=1)
        day_after = now + timedelta(days=2)
        # Next Monday
        days_until_monday = (7 - now.weekday()) % 7
        if days_until_monday == 0:
            days_until_monday = 7
        next_monday = now + timedelta(days=days_until_monday)

        system_prompt = TASK_EXTRACTION_SYSTEM.format(
            today=now.strftime("%Y-%m-%d"),
            tomorrow=tomorrow.strftime("%Y-%m-%d"),
            day_after=day_after.strftime("%Y-%m-%d"),
            next_monday=next_monday.strftime("%Y-%m-%d"),
            timezone=timezone,
        )
        user_prompt = TASK_EXTRACTION_USER.format(message=message)

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        try:
            raw_response = await self.provider.chat(messages, temperature=0.1, max_tokens=2048)
            actions = self._parse_response(raw_response)
            return ParseResult(actions=actions, raw_response=raw_response)
        except Exception as exc:
            logger.error("Task parsing failed: %s", exc)
            return ParseResult(raw_response=None, error=str(exc))

    def _parse_response(self, raw: str) -> list[DetectedAction]:
        """Parse LLM JSON response into validated DetectedAction list."""
        cleaned = self._extract_json(raw)
        try:
            data = json.loads(cleaned)
        except json.JSONDecodeError:
            logger.warning("Failed to parse LLM response as JSON: %s", raw[:200])
            return self._fallback_parse(raw)

        if isinstance(data, dict):
            # Some models wrap in {"actions": [...]}
            data = data.get("actions", [data])

        if not isinstance(data, list):
            logger.warning("LLM returned non-list: %s", type(data))
            return []

        actions = []
        for item in data:
            try:
                action = DetectedAction.model_validate(item)
                actions.append(action)
            except Exception as exc:
                logger.warning("Skipping invalid action: %s – %s", item, exc)
        return actions

    @staticmethod
    def _extract_json(text: str) -> str:
        """Strip markdown fences and find JSON array/object."""
        # Remove markdown code fences
        text = re.sub(r"```(?:json)?\s*", "", text)
        text = re.sub(r"```\s*$", "", text)
        text = text.strip()

        # Try to find a JSON array
        match = re.search(r"(\[.*\])", text, re.DOTALL)
        if match:
            return match.group(1)

        # Try to find a JSON object
        match = re.search(r"(\{.*\})", text, re.DOTALL)
        if match:
            return match.group(1)

        return text

    @staticmethod
    def _fallback_parse(raw: str) -> list[DetectedAction]:
        """Last resort: try to extract something useful from malformed output."""
        logger.info("Attempting fallback parse of LLM output.")
        # Try to find any JSON-like structures
        matches = re.findall(r"\{[^{}]+\}", raw)
        actions = []
        for m in matches:
            try:
                data = json.loads(m)
                action = DetectedAction.model_validate(data)
                actions.append(action)
            except Exception:
                continue
        return actions
