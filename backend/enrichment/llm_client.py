from __future__ import annotations

import asyncio
import logging
import re
import time
from abc import ABC, abstractmethod

from groq import AsyncGroq
from tenacity import (
    before_sleep_log,
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)

from backend.enrichment.models import SemanticProfile

logger = logging.getLogger(__name__)

_GROQ_MODEL = "llama-3.3-70b-versatile"


# ---------------------------------------------------------------------------
# Rate limiter
# ---------------------------------------------------------------------------

class RateLimiter:
    """Fixed-interval rate limiter: one slot every (60/rpm) seconds."""

    def __init__(self, rpm: int = 28) -> None:
        self._interval = 60.0 / rpm
        self._next_allowed: float = 0.0
        self._lock = asyncio.Lock()

    async def acquire(self) -> None:
        async with self._lock:
            now = time.monotonic()
            wait = self._next_allowed - now
            if wait > 0:
                await asyncio.sleep(wait)
            self._next_allowed = time.monotonic() + self._interval


# ---------------------------------------------------------------------------
# Retry predicate — only retry transient errors, not auth/bad-request
# ---------------------------------------------------------------------------

def _is_transient(exc: BaseException) -> bool:
    """Retry only on rate-limit (429) or server errors (5xx), not on 4xx auth failures."""
    msg = str(exc)
    return any(code in msg for code in ["429", "500", "502", "503", "504"])


# ---------------------------------------------------------------------------
# Abstract interface
# ---------------------------------------------------------------------------

class EnrichmentClient(ABC):
    @abstractmethod
    async def extract_profile(self, prompt: str) -> SemanticProfile:
        """Send prompt to the LLM and return a validated SemanticProfile."""


# ---------------------------------------------------------------------------
# JSON extraction helper
# ---------------------------------------------------------------------------

def _extract_json(text: str) -> str:
    text = re.sub(r"```(?:json)?\s*", "", text).strip().rstrip("`").strip()
    start = text.find("{")
    if start == -1:
        raise ValueError("No JSON object in response")
    depth = 0
    for i, ch in enumerate(text[start:], start):
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[start : i + 1]
    raise ValueError("Unterminated JSON object")


# ---------------------------------------------------------------------------
# Groq implementation
# ---------------------------------------------------------------------------

class GroqEnrichmentClient(EnrichmentClient):
    def __init__(self, api_key: str, rpm: int = 28) -> None:
        self._client = AsyncGroq(api_key=api_key)
        self._rate_limiter = RateLimiter(rpm=rpm)

    @retry(
        stop=stop_after_attempt(4),
        wait=wait_exponential(multiplier=2, min=5, max=60),
        retry=retry_if_exception(_is_transient),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        reraise=True,
    )
    async def _call(self, prompt: str) -> str:
        await self._rate_limiter.acquire()
        response = await self._client.chat.completions.create(
            model=_GROQ_MODEL,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0.2,
        )
        return response.choices[0].message.content

    async def extract_profile(self, prompt: str) -> SemanticProfile:
        raw = await self._call(prompt)
        try:
            return SemanticProfile.model_validate_json(raw)
        except Exception:
            try:
                return SemanticProfile.model_validate_json(_extract_json(raw))
            except Exception as exc:
                logger.error("Failed to parse LLM response:\n%s", raw[:600])
                raise ValueError(f"Could not parse as SemanticProfile: {exc}") from exc


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------

def get_enrichment_client(api_key: str, rpm: int = 28) -> EnrichmentClient:
    return GroqEnrichmentClient(api_key=api_key, rpm=rpm)
