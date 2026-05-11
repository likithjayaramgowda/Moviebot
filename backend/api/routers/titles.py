from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.common.db import get_db
from backend.ingestion.models import CastMember, Title

router = APIRouter(prefix="/api", tags=["titles"])


class CastOut(BaseModel):
    person_tmdb_id: int | None
    name: str
    character: str | None
    order: int


class TitleDetailOut(BaseModel):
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
    cast: list[CastOut]
    semantic_profile: dict | None

    model_config = ConfigDict(from_attributes=True)


@router.get("/titles/{tmdb_id}", response_model=TitleDetailOut)
async def get_title(tmdb_id: int, session: AsyncSession = Depends(get_db)) -> TitleDetailOut:
    result = await session.execute(
        select(Title)
        .where(Title.tmdb_id == tmdb_id)
        .options(selectinload(Title.genres), selectinload(Title.cast_members))
    )
    title = result.scalar_one_or_none()
    if title is None:
        raise HTTPException(status_code=404, detail="Title not found")

    cast = sorted(title.cast_members, key=lambda c: c.cast_order)
    return TitleDetailOut(
        tmdb_id=title.tmdb_id,
        media_type=title.media_type,
        title=title.title,
        original_title=title.original_title,
        year=title.year,
        runtime=title.runtime,
        genres=[g.name for g in title.genres],
        director=title.director,
        plot_summary=title.plot_summary,
        poster_url=title.poster_url,
        tmdb_rating=title.tmdb_rating,
        vote_count=title.vote_count,
        language=title.language,
        country=title.country,
        cast=[
            CastOut(
                person_tmdb_id=c.person_tmdb_id,
                name=c.name,
                character=c.character_name,
                order=c.cast_order,
            )
            for c in cast
        ],
        semantic_profile=title.semantic_profile,
    )


@router.get("/titles/{tmdb_id}/profile")
async def get_profile(tmdb_id: int, session: AsyncSession = Depends(get_db)) -> dict:
    result = await session.execute(select(Title).where(Title.tmdb_id == tmdb_id))
    title = result.scalar_one_or_none()
    if title is None:
        raise HTTPException(status_code=404, detail="Title not found")
    if title.semantic_profile is None:
        raise HTTPException(status_code=404, detail="No semantic profile yet — run enrichment first")
    return title.semantic_profile
