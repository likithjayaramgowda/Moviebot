from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.ingestion.models import CastMember, Genre, Title, title_genres_table
from backend.query.models import HardFilters


def _build_filter_query(filters: HardFilters):
    q = select(Title)

    if filters.genres:
        genre_sq = (
            select(title_genres_table.c.title_id)
            .join(Genre, Genre.id == title_genres_table.c.genre_id)
            .where(Genre.name.in_(filters.genres))
            .distinct()
        )
        q = q.where(Title.id.in_(genre_sq))

    if filters.year_min is not None:
        q = q.where(Title.year >= filters.year_min)
    if filters.year_max is not None:
        q = q.where(Title.year <= filters.year_max)
    if filters.rating_min is not None:
        q = q.where(Title.tmdb_rating >= filters.rating_min)
    if filters.content_type in ("movie", "tv"):
        q = q.where(Title.media_type == filters.content_type)
    if filters.language:
        q = q.where(Title.language == filters.language)

    for name in filters.cast_includes:
        cast_sq = (
            select(CastMember.title_id)
            .where(CastMember.name.ilike(f"%{name}%"))
            .distinct()
        )
        q = q.where(Title.id.in_(cast_sq))

    for name in filters.director_includes:
        q = q.where(Title.director.ilike(f"%{name}%"))

    return q


async def count_candidates(session: AsyncSession, filters: HardFilters) -> int:
    """Count titles matching the hard filters (for routing heuristic)."""
    base = _build_filter_query(filters)
    count_q = select(func.count()).select_from(base.subquery())
    return (await session.execute(count_q)).scalar_one()


async def get_candidate_tmdb_ids(session: AsyncSession, filters: HardFilters) -> set[int]:
    """Return all tmdb_ids matching the hard filters."""
    q = _build_filter_query(filters).with_only_columns(Title.tmdb_id)
    rows = await session.execute(q)
    return {r[0] for r in rows.all()}


async def get_titles_by_tmdb_ids(
    session: AsyncSession,
    tmdb_ids: list[int],
) -> dict[int, Title]:
    """Fetch full Title rows (with genres) for a list of tmdb_ids."""
    if not tmdb_ids:
        return {}
    q = (
        select(Title)
        .options(selectinload(Title.genres))
        .where(Title.tmdb_id.in_(tmdb_ids))
    )
    rows = await session.execute(q)
    return {t.tmdb_id: t for t in rows.scalars().all()}


async def get_filter_candidates_with_titles(
    session: AsyncSession,
    filters: HardFilters,
    limit: int = 50,
) -> list[Title]:
    """Fetch top titles (by rating) matching hard filters — for pure filter path."""
    q = (
        _build_filter_query(filters)
        .options(selectinload(Title.genres))
        .order_by(Title.tmdb_rating.desc().nulls_last())
        .limit(limit)
    )
    rows = await session.execute(q)
    return list(rows.scalars().all())
