from __future__ import annotations

import asyncio
import logging

import httpx
from tenacity import (
    before_sleep_log,
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)

logger = logging.getLogger(__name__)

POSTER_BASE = "https://image.tmdb.org/t/p/w500"
_TMDB_BASE = "https://api.themoviedb.org/3"


def _is_rate_limited(exc: BaseException) -> bool:
    return isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code == 429


def _is_server_error(exc: BaseException) -> bool:
    return isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code >= 500


class TmdbClient:
    """Async TMDB API v3 client with automatic retry and rate-limit handling."""

    def __init__(self, api_key: str) -> None:
        self._api_key = api_key
        # Bearer token (read-access token, starts with eyJ) vs plain API key
        if api_key.startswith("eyJ"):
            headers = {"Authorization": f"Bearer {api_key}"}
            self._key_param: dict[str, str] = {}
        else:
            headers = {}
            self._key_param = {"api_key": api_key}

        self._client = httpx.AsyncClient(
            base_url=_TMDB_BASE,
            headers=headers,
            timeout=30.0,
        )

    async def __aenter__(self) -> TmdbClient:
        return self

    async def __aexit__(self, *_: object) -> None:
        await self._client.aclose()

    async def aclose(self) -> None:
        await self._client.aclose()

    @retry(
        stop=stop_after_attempt(4),
        wait=wait_exponential(multiplier=2, min=1, max=30),
        retry=retry_if_exception(lambda e: _is_rate_limited(e) or _is_server_error(e)),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        reraise=True,
    )
    async def _get(self, path: str, params: dict | None = None) -> dict:
        merged = {**self._key_param, **(params or {})}
        response = await self._client.get(path, params=merged)
        if response.status_code == 429:
            retry_after = int(response.headers.get("Retry-After", "5"))
            logger.warning("Rate limited — sleeping %ds", retry_after)
            await asyncio.sleep(retry_after)
            response.raise_for_status()
        response.raise_for_status()
        return response.json()  # type: ignore[no-any-return]

    # ---- Discovery endpoints ------------------------------------------------

    async def get_top_rated_movies(self, page: int = 1) -> dict:
        return await self._get("/movie/top_rated", {"page": page, "language": "en-US"})

    async def get_top_rated_tv(self, page: int = 1) -> dict:
        return await self._get("/tv/top_rated", {"page": page, "language": "en-US"})

    # ---- Detail endpoints ---------------------------------------------------

    async def get_movie_details(self, movie_id: int) -> dict:
        return await self._get(f"/movie/{movie_id}", {"language": "en-US"})

    async def get_tv_details(self, series_id: int) -> dict:
        return await self._get(f"/tv/{series_id}", {"language": "en-US"})

    async def get_movie_credits(self, movie_id: int) -> dict:
        return await self._get(f"/movie/{movie_id}/credits", {"language": "en-US"})

    async def get_tv_credits(self, series_id: int) -> dict:
        return await self._get(f"/tv/{series_id}/credits", {"language": "en-US"})
