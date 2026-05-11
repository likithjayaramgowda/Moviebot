from __future__ import annotations

import asyncio
import logging

from backend.common.config import get_settings
from backend.common.db import create_all, get_session
from backend.indexing.structured import upsert_title
from backend.ingestion.normalizer import MasterRecord, normalize_movie, normalize_tv
from backend.ingestion.tmdb_client import TmdbClient

logger = logging.getLogger(__name__)

_CONCURRENCY = 10  # simultaneous detail+credits fetches


async def _fetch_details(
    client: TmdbClient,
    tmdb_id: int,
    media_type: str,
    sem: asyncio.Semaphore,
) -> tuple[dict, dict]:
    async with sem:
        if media_type == "movie":
            details, credits = await asyncio.gather(
                client.get_movie_details(tmdb_id),
                client.get_movie_credits(tmdb_id),
            )
        else:
            details, credits = await asyncio.gather(
                client.get_tv_details(tmdb_id),
                client.get_tv_credits(tmdb_id),
            )
        return details, credits


async def _collect_basics(
    client: TmdbClient,
    media_type: str,
    pages: int,
) -> list[dict]:
    """Fetch all discover/top_rated pages and return the raw result items."""
    basics: list[dict] = []
    get_page = client.get_top_rated_movies if media_type == "movie" else client.get_top_rated_tv

    for page in range(1, pages + 1):
        try:
            data = await get_page(page)
        except Exception as exc:
            logger.warning("Page %d fetch failed (%s) — stopping early", page, exc)
            break

        results = data.get("results", [])
        if not results:
            logger.info("No results on page %d — stopping early", page)
            break

        basics.extend(results)
        total_pages = data.get("total_pages", pages)
        logger.info(
            "[%s] page %d/%d — %d titles so far",
            media_type,
            page,
            min(pages, total_pages),
            len(basics),
        )

        if page >= total_pages:
            break

        await asyncio.sleep(0.05)  # tiny courtesy delay between pages

    return basics


async def run_ingestion(
    movie_pages: int = 50,
    tv_pages: int = 25,
    concurrency: int = _CONCURRENCY,
    skip_details: bool = False,
) -> dict[str, int]:
    """
    Full ingestion pipeline.

    Returns counts: {"movies": N, "tv": N, "errors": N}
    """
    settings = get_settings()
    if not settings.tmdb_api_key:
        raise RuntimeError("TMDB_API_KEY is not set in .env")

    await create_all()

    sem = asyncio.Semaphore(concurrency)
    counts = {"movies": 0, "tv": 0, "errors": 0}

    async with TmdbClient(settings.tmdb_api_key) as client:
        # 1. Collect basic listings
        movie_basics = await _collect_basics(client, "movie", movie_pages)
        tv_basics = await _collect_basics(client, "tv", tv_pages)
        logger.info("Discover done — %d movies, %d TV shows", len(movie_basics), len(tv_basics))

        all_basics: list[tuple[dict, str]] = (
            [(b, "movie") for b in movie_basics] + [(b, "tv") for b in tv_basics]
        )

        # 2. Fetch details + credits concurrently (or skip for speed)
        if skip_details:
            detail_results: list[tuple[dict, dict] | BaseException] = [
                ({}, {}) for _ in all_basics
            ]
        else:
            logger.info("Fetching details for %d titles (concurrency=%d)…", len(all_basics), concurrency)
            tasks = [
                _fetch_details(client, basic["id"], media_type, sem)
                for basic, media_type in all_basics
            ]
            detail_results = await asyncio.gather(*tasks, return_exceptions=True)

        # 3. Normalize + upsert in one transaction per batch of 100
        BATCH = 100
        async with get_session() as session:
            for i, ((basic, media_type), det) in enumerate(zip(all_basics, detail_results)):
                if isinstance(det, BaseException):
                    logger.warning("Skipping tmdb_id=%s: %s", basic.get("id"), det)
                    counts["errors"] += 1
                    continue

                details, credits = det
                try:
                    if media_type == "movie":
                        record: MasterRecord = normalize_movie(basic, details or None, credits or None)
                    else:
                        record = normalize_tv(basic, details or None, credits or None)

                    await upsert_title(session, record)
                    counts[media_type if media_type == "tv" else "movies"] += 1
                except Exception as exc:
                    logger.warning("Normalise/upsert failed for %s: %s", basic.get("id"), exc)
                    counts["errors"] += 1

                # Commit in batches to avoid holding a huge transaction
                if (i + 1) % BATCH == 0:
                    await session.commit()
                    logger.info("Committed batch — %d processed so far", i + 1)

            await session.commit()

    logger.info("Ingestion complete: %s", counts)
    return counts
