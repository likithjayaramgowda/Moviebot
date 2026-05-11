from __future__ import annotations

import logging
import time
from datetime import datetime

from sqlalchemy import select

from backend.common.config import get_settings
from backend.common.db import create_all, get_session
from backend.enrichment.cache import compute_content_hash, get_cached, set_cached
from backend.enrichment.extractor import extract_profile
from backend.ingestion.models import Title
from backend.ingestion.normalizer import CastEntry, MasterRecord

logger = logging.getLogger(__name__)


def _title_to_master_record(t: Title, cast_rows: list) -> MasterRecord:
    """Convert a loaded Title ORM row into a MasterRecord for the extractor."""
    return MasterRecord(
        tmdb_id=t.tmdb_id,
        media_type=t.media_type,
        title=t.title,
        original_title=t.original_title,
        release_year=t.year,
        runtime=t.runtime,
        genres=[],
        genre_tmdb_ids=[],
        cast=[
            CastEntry(
                person_tmdb_id=c.person_tmdb_id,
                name=c.name,
                character=c.character_name,
                order=c.cast_order,
            )
            for c in sorted(cast_rows, key=lambda x: x.cast_order)[:10]
        ],
        director=t.director,
        plot_summary=t.plot_summary,
        poster_url=t.poster_url,
        tmdb_rating=t.tmdb_rating,
        vote_count=t.vote_count,
        language=t.language,
        country=t.country,
    )


def _make_client(provider: str, settings, rpm: int):
    if provider == "groq":
        if not settings.groq_api_key:
            raise RuntimeError("GROQ_API_KEY is not set in .env")
        from backend.enrichment.llm_client import get_enrichment_client
        return get_enrichment_client(settings.groq_api_key, rpm=rpm)
    else:  # openrouter (default)
        if not settings.openrouter_api_key:
            raise RuntimeError("OPENROUTER_API_KEY is not set in .env")
        from backend.enrichment.openrouter_client import OpenRouterEnrichmentClient
        return OpenRouterEnrichmentClient(settings.openrouter_api_key)


async def run_enrichment(
    provider: str = "openrouter",
    limit: int | None = None,
    resume: bool = True,
    rpm: int = 14,
    force: bool = False,
    title_id: int | None = None,
) -> dict[str, int]:
    """
    Enrich titles with LLM-extracted semantic profiles.

    Args:
        provider: "openrouter" (default) or "groq".
        limit:    Process at most N titles.
        resume:   Skip titles that already have enriched_at set (default True).
        rpm:      Groq RPM limit (only used when provider="groq").
        force:    Re-enrich even if enriched_at is set (overrides resume).
        title_id: Enrich a single title by TMDB ID.
    """
    settings = get_settings()
    await create_all()

    client = _make_client(provider, settings, rpm)
    counts: dict[str, int] = {"enriched": 0, "cached": 0, "failed": 0, "skipped": 0}

    async with get_session() as session:
        from sqlalchemy.orm import selectinload

        q = select(Title).options(selectinload(Title.cast_members))

        if title_id is not None:
            q = q.where(Title.tmdb_id == title_id)
        else:
            if resume and not force:
                q = q.where(Title.enriched_at.is_(None))
            if limit:
                q = q.limit(limit)
            q = q.order_by(Title.tmdb_rating.desc().nulls_last())

        result = await session.execute(q)
        titles = result.scalars().all()

    logger.info(
        "Enriching %d titles (provider=%s, resume=%s, force=%s)",
        len(titles), provider, resume, force,
    )

    start_time = time.monotonic()

    for i, title in enumerate(titles, 1):
        content_hash = compute_content_hash(title.title, title.year, title.plot_summary)

        profile = None if force else get_cached(title.tmdb_id, content_hash)

        if profile is not None:
            logger.debug("[%d/%d] Cache hit: %s", i, len(titles), title.title)
            counts["cached"] += 1
        else:
            record = _title_to_master_record(title, title.cast_members)
            logger.info("[%d/%d] Enriching: %s (%s)", i, len(titles), title.title, title.year)
            try:
                profile = await extract_profile(record, client)
                set_cached(title.tmdb_id, content_hash, profile)
                counts["enriched"] += 1
            except Exception as exc:
                logger.warning(
                    "[%d/%d] FAILED %s (tmdb_id=%s): %s",
                    i, len(titles), title.title, title.tmdb_id, exc,
                )
                counts["failed"] += 1
                continue

        # Persist profile to SQLite
        async with get_session() as session:
            t = await session.get(Title, title.id)
            if t is None:
                continue
            t.semantic_profile = profile.model_dump()
            t.enriched_at = datetime.utcnow()
            await session.commit()

        if i % 10 == 0:
            elapsed = time.monotonic() - start_time
            rate = i / elapsed if elapsed > 0 else 0
            eta_s = (len(titles) - i) / rate if rate > 0 else 0
            logger.info(
                "Progress: %d/%d — enriched=%d cached=%d failed=%d  "
                "rate=%.1f/min  ETA=~%.0fmin",
                i, len(titles), counts["enriched"], counts["cached"], counts["failed"],
                rate * 60, eta_s / 60,
            )

    elapsed = time.monotonic() - start_time
    logger.info("Enrichment complete in %.1fs: %s", elapsed, counts)
    return counts
