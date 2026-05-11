"""
openrouter_client.py — OpenRouter-backed enrichment client with model rotation.

Uses the OpenAI-compatible API at https://openrouter.ai/api/v1.
Rotates across free-tier models to spread the per-model rate limits.
Tracks daily request counts in data/cache/openrouter_usage.json.

Free-tier model limits (as of 2026-05-06):
  meta-llama/llama-3.3-70b-instruct:free  — 8 RPM, ~200 req/day
  nousresearch/hermes-3-llama-3.1-405b:free — 8 RPM (estimated), ~200 req/day
  Add new :free models to FREE_MODELS as they become available.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path

from openai import AsyncOpenAI, NotFoundError, RateLimitError
from tenacity import (
    before_sleep_log,
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_fixed,
)

from backend.enrichment.llm_client import EnrichmentClient, _extract_json
from backend.enrichment.models import SemanticProfile

logger = logging.getLogger(__name__)

_OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
_DAILY_CAP_PER_MODEL = 200

# Confirmed working free-tier models on OpenRouter (as of 2026-05-06).
# Update this list when models are added/removed from the free tier.
FREE_MODELS: list[str] = [
    "meta-llama/llama-3.3-70b-instruct:free",
    "nousresearch/hermes-3-llama-3.1-405b:free",
]

# Conservative pacing: 7.5s per model slot = ~8 RPM per model, plus headroom
_REQUEST_INTERVAL = 8.0  # seconds between requests on the same model
_RATE_LIMIT_BACKOFF = 65.0  # seconds to wait after a 429 before retrying same model


# ---------------------------------------------------------------------------
# Daily usage tracker
# ---------------------------------------------------------------------------

def _today_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


_USAGE_FILE = Path("data/cache/openrouter_usage.json")


def _load_usage() -> dict:
    if _USAGE_FILE.exists():
        try:
            return json.loads(_USAGE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def _save_usage(usage: dict) -> None:
    _USAGE_FILE.parent.mkdir(parents=True, exist_ok=True)
    _USAGE_FILE.write_text(json.dumps(usage, indent=2), encoding="utf-8")


class ModelUsageTracker:
    """Thread-safe daily request counter persisted in data/cache/openrouter_usage.json."""

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._usage: dict = _load_usage()

    def _key(self, model: str) -> str:
        return f"{_today_utc()}:{model}"

    async def increment(self, model: str) -> int:
        async with self._lock:
            key = self._key(model)
            self._usage[key] = self._usage.get(key, 0) + 1
            _save_usage(self._usage)
            return self._usage[key]

    async def count(self, model: str) -> int:
        async with self._lock:
            return self._usage.get(self._key(model), 0)

    async def is_capped(self, model: str) -> bool:
        return await self.count(model) >= _DAILY_CAP_PER_MODEL

    async def daily_summary(self) -> dict[str, int]:
        today = _today_utc()
        async with self._lock:
            return {
                k.split(":", 1)[1]: v
                for k, v in self._usage.items()
                if k.startswith(today)
            }


# ---------------------------------------------------------------------------
# Per-model rate limiter
# ---------------------------------------------------------------------------

class _ModelRateLimiter:
    """Ensures minimum interval between calls to the same model."""

    def __init__(self, interval: float) -> None:
        self._interval = interval
        self._next_allowed: dict[str, float] = {}
        self._lock = asyncio.Lock()

    async def acquire(self, model: str) -> None:
        async with self._lock:
            now = time.monotonic()
            wait = self._next_allowed.get(model, 0.0) - now
            if wait > 0:
                await asyncio.sleep(wait)
            self._next_allowed[model] = time.monotonic() + self._interval

    def mark_rate_limited(self, model: str) -> None:
        """Push out the next-allowed time by the full backoff period."""
        self._next_allowed[model] = time.monotonic() + _RATE_LIMIT_BACKOFF
        logger.info(
            "Model %s rate-limited — backing off %.0fs",
            model.split("/")[-1], _RATE_LIMIT_BACKOFF,
        )


# ---------------------------------------------------------------------------
# OpenRouter client
# ---------------------------------------------------------------------------

class OpenRouterEnrichmentClient(EnrichmentClient):
    """
    Enrichment client backed by OpenRouter free-tier models.

    - Rotates across FREE_MODELS round-robin.
    - Per-model rate limiter enforces _REQUEST_INTERVAL between calls.
    - On 429: backs off _RATE_LIMIT_BACKOFF seconds, then falls back to next model.
    - On 404: marks the model dead for this session (no endpoints available).
    - On parse validation error: retries once with a stricter prompt.
    """

    def __init__(self, api_key: str) -> None:
        self._client = AsyncOpenAI(
            api_key=api_key,
            base_url=_OPENROUTER_BASE_URL,
        )
        self._tracker = ModelUsageTracker()
        self._rate_limiter = _ModelRateLimiter(_REQUEST_INTERVAL)
        self._dead_models: set[str] = set()
        self._model_idx = 0
        self._idx_lock = asyncio.Lock()

    async def _next_model(self) -> str | None:
        """Return next non-dead, non-capped model. None if all exhausted."""
        async with self._idx_lock:
            for _ in range(len(FREE_MODELS)):
                model = FREE_MODELS[self._model_idx % len(FREE_MODELS)]
                self._model_idx += 1
                if model not in self._dead_models and not await self._tracker.is_capped(model):
                    return model
        return None

    async def _call_model(self, model: str, prompt: str) -> str:
        """Make a single API call with per-model pacing."""
        await self._rate_limiter.acquire(model)
        response = await self._client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0.2,
        )
        return response.choices[0].message.content or ""

    async def _parse_profile(self, raw: str) -> SemanticProfile:
        try:
            return SemanticProfile.model_validate_json(raw)
        except Exception:
            return SemanticProfile.model_validate_json(_extract_json(raw))

    async def extract_profile(self, prompt: str) -> SemanticProfile:
        """
        Try models in rotation. Falls back on 404/429/parse errors.
        Raises RuntimeError if all models fail or are unavailable.
        """
        tried: list[str] = []

        # Try each model once
        for _ in range(len(FREE_MODELS)):
            model = await self._next_model()
            if model is None or model in tried:
                break
            tried.append(model)

            try:
                raw = await self._call_model(model, prompt)

            except NotFoundError:
                logger.warning("Model %s: 404 — marking dead for session", model)
                self._dead_models.add(model)
                continue

            except RateLimitError as exc:
                logger.warning(
                    "Model %s: 429 — backing off %.0fs  (%s)",
                    model.split("/")[-1], _RATE_LIMIT_BACKOFF, str(exc)[:80],
                )
                self._rate_limiter.mark_rate_limited(model)
                # Try the next model immediately; this one will be available again later
                continue

            except Exception as exc:
                logger.warning("Model %s: unexpected error %s", model, str(exc)[:120])
                continue

            # Validate the response
            try:
                profile = await self._parse_profile(raw)
            except Exception:
                # One retry with stricter prompt
                logger.warning("Model %s: parse failed, retrying with strict prompt", model)
                strict = prompt + "\n\nCRITICAL: Return ONLY valid JSON matching the schema. No prose, no markdown."
                try:
                    await self._rate_limiter.acquire(model)
                    raw2 = await self._client.chat.completions.create(
                        model=model,
                        messages=[{"role": "user", "content": strict}],
                        response_format={"type": "json_object"},
                        temperature=0.1,
                    )
                    profile = await self._parse_profile(raw2.choices[0].message.content or "")
                except Exception as exc2:
                    logger.warning("Model %s: strict retry also failed: %s", model, str(exc2)[:80])
                    continue

            count = await self._tracker.increment(model)
            remaining = _DAILY_CAP_PER_MODEL - count
            logger.info(
                "OpenRouter model=%-40s  used_today=%d  remaining=%d",
                model.split("/")[-1], count, remaining,
            )
            return profile

        # All models failed on first pass — if any were rate-limited, wait and retry once
        rate_limited = [m for m in tried if m not in self._dead_models]
        if rate_limited:
            logger.info(
                "All models rate-limited. Waiting %.0fs then retrying %s ...",
                _RATE_LIMIT_BACKOFF, rate_limited[0].split("/")[-1],
            )
            await asyncio.sleep(_RATE_LIMIT_BACKOFF)
            model = rate_limited[0]
            try:
                raw = await self._call_model(model, prompt)
                profile = await self._parse_profile(raw)
                count = await self._tracker.increment(model)
                logger.info(
                    "OpenRouter model=%s (after backoff) used_today=%d",
                    model.split("/")[-1], count,
                )
                return profile
            except Exception as exc:
                raise RuntimeError(
                    f"All models failed after backoff. Last error: {exc}"
                ) from exc

        dead_note = f" (dead: {sorted(self._dead_models)})" if self._dead_models else ""
        raise RuntimeError(
            f"All OpenRouter models exhausted. Tried: {tried}{dead_note}. "
            "Run: python scripts/run_enrichment.py --usage"
        )

    async def daily_usage(self) -> dict[str, int]:
        return await self._tracker.daily_summary()

    async def remaining_today(self) -> dict[str, int]:
        summary = await self._tracker.daily_summary()
        return {m: _DAILY_CAP_PER_MODEL - summary.get(m, 0) for m in FREE_MODELS}
