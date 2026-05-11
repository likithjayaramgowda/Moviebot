from __future__ import annotations

import math
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.common.db import get_db
from backend.ingestion.models import CastMember, Genre, Title, title_genres_table

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["search"])


# ---------------------------------------------------------------------------
# Response models
# ---------------------------------------------------------------------------

class CastEntryOut(BaseModel):
    person_tmdb_id: int | None
    name: str
    character: str | None
    order: int


class TitleOut(BaseModel):
    tmdb_id: int
    media_type: str
    title: str
    original_title: str | None
    year: int | None
    runtime: int | None
    genres: list[str]
    director: str | None
    plot_summary: str | None
    poster_url: str | None
    tmdb_rating: float | None
    vote_count: int
    language: str | None
    country: str | None

    model_config = ConfigDict(from_attributes=True)

    @classmethod
    def from_orm(cls, t: Title) -> TitleOut:
        return cls(
            tmdb_id=t.tmdb_id,
            media_type=t.media_type,
            title=t.title,
            original_title=t.original_title,
            year=t.year,
            runtime=t.runtime,
            genres=[g.name for g in t.genres],
            director=t.director,
            plot_summary=t.plot_summary,
            poster_url=t.poster_url,
            tmdb_rating=t.tmdb_rating,
            vote_count=t.vote_count,
            language=t.language,
            country=t.country,
        )


class SearchResponse(BaseModel):
    total: int
    page: int
    page_size: int
    total_pages: int
    results: list[TitleOut]


class GenreOut(BaseModel):
    name: str
    tmdb_genre_id: int


# ---------------------------------------------------------------------------
# Query builder
# ---------------------------------------------------------------------------

def _build_query(
    genres: list[str],
    year_min: int | None,
    year_max: int | None,
    rating_min: float | None,
    media_type: str | None,
    cast_name: str | None,
    director: str | None,
):
    q = select(Title).options(selectinload(Title.genres))

    if genres:
        genre_ids_sq = (
            select(title_genres_table.c.title_id)
            .join(Genre, Genre.id == title_genres_table.c.genre_id)
            .where(Genre.name.in_(genres))
            .distinct()
        )
        q = q.where(Title.id.in_(genre_ids_sq))

    if year_min is not None:
        q = q.where(Title.year >= year_min)
    if year_max is not None:
        q = q.where(Title.year <= year_max)
    if rating_min is not None:
        q = q.where(Title.tmdb_rating >= rating_min)
    if media_type in ("movie", "tv"):
        q = q.where(Title.media_type == media_type)

    if cast_name:
        cast_sq = (
            select(CastMember.title_id)
            .where(CastMember.name.ilike(f"%{cast_name}%"))
            .distinct()
        )
        q = q.where(Title.id.in_(cast_sq))

    if director:
        q = q.where(Title.director.ilike(f"%{director}%"))

    return q


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@router.get("/search", response_model=SearchResponse)
async def search(
    genres: Annotated[list[str], Query()] = [],
    year_min: int | None = None,
    year_max: int | None = None,
    rating_min: float | None = None,
    type: str | None = None,
    cast_name: str | None = None,
    director: str | None = None,
    sort_by: str = "rating",
    sort_order: str = "desc",
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    session: AsyncSession = Depends(get_db),
) -> SearchResponse:
    base_q = _build_query(genres, year_min, year_max, rating_min, type, cast_name, director)

    count_q = select(func.count()).select_from(base_q.subquery())
    total: int = (await session.execute(count_q)).scalar_one()

    sort_col = {
        "rating": Title.tmdb_rating,
        "year": Title.year,
        "title": Title.title,
        "votes": Title.vote_count,
    }.get(sort_by, Title.tmdb_rating)
    order_expr = sort_col.desc() if sort_order != "asc" else sort_col.asc()

    rows = await session.execute(
        base_q.order_by(order_expr).offset((page - 1) * page_size).limit(page_size)
    )
    titles = rows.scalars().all()

    return SearchResponse(
        total=total,
        page=page,
        page_size=page_size,
        total_pages=math.ceil(total / page_size) if total else 0,
        results=[TitleOut.from_orm(t) for t in titles],
    )


@router.get("/genres", response_model=list[GenreOut])
async def list_genres(session: AsyncSession = Depends(get_db)) -> list[GenreOut]:
    rows = await session.execute(select(Genre).order_by(Genre.name))
    return [GenreOut(name=g.name, tmdb_genre_id=g.tmdb_genre_id) for g in rows.scalars().all()]
