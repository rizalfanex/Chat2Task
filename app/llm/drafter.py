"""Drafter – generates ready-to-send message drafts via LLM."""

from __future__ import annotations

import logging

from app.llm.prompts import DRAFT_SYSTEM, DRAFT_USER
from app.llm.provider import LLMProvider

logger = logging.getLogger(__name__)


class Drafter:
    def __init__(self, provider: LLMProvider) -> None:
        self.provider = provider

    async def draft(
        self,
        request: str,
        target: str = "general",
        style: str = "concise",
        context: str = "",
    ) -> str:
        messages = [
            {"role": "system", "content": DRAFT_SYSTEM.format(style=style, target=target)},
            {"role": "user", "content": DRAFT_USER.format(request=request, context=context)},
        ]
        try:
            return await self.provider.chat(messages, temperature=0.3, max_tokens=1024)
        except Exception as exc:
            logger.error("Draft generation failed: %s", exc)
            return f"⚠️ Draft generation failed: {exc}"
