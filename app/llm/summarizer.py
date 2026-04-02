"""Summarizer – generates concise summaries via LLM."""

from __future__ import annotations

import logging

from app.llm.prompts import SUMMARIZE_SYSTEM, SUMMARIZE_USER
from app.llm.provider import LLMProvider

logger = logging.getLogger(__name__)


class Summarizer:
    def __init__(self, provider: LLMProvider) -> None:
        self.provider = provider

    async def summarize(self, text: str, style: str = "concise") -> str:
        messages = [
            {"role": "system", "content": SUMMARIZE_SYSTEM.format(style=style)},
            {"role": "user", "content": SUMMARIZE_USER.format(text=text)},
        ]
        try:
            return await self.provider.chat(messages, temperature=0.2, max_tokens=1024)
        except Exception as exc:
            logger.error("Summarization failed: %s", exc)
            return f"⚠️ Summarization failed: {exc}"
