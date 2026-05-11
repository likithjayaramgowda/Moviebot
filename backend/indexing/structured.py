from __future__ import annotations

import logging

from sqlalchemy import delete, insert, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.ingestion.models import CastMember, Genre, Title, title_genres_table
from backend.ingestion.normalizer import MasterRecord

logger = logging.getLogger(__name__)


async def _get_or_create_genre(session: AsyncSession, tmdb_id: int, name: str) -> Genre:
    result = await session.execute(select(Genre).where(Genre.tmdb_genre_id == tmdb_id))
    genre = result.scalar_one_or_none()
    if genre is None:
        genre = Genre(tmdb_genre_id=tmdb_id, name=name)
        session.add(genre)
        await session.flush()
    return genre


async def upsert_title(session: AsyncSession, record: MasterRecord) -> Title:
    """Insert or update a title row keyed on tmdb_id. Returns the ORM object."""
    result = await session.execute(select(Title).where(Title.tmdb_id == record.tmdb_id))
    title = result.scalar_one_or_none()

    if title is None:
        title = Title(tmdb_id=record.tmdb_id)
        session.add(title)

    title.media_type = record.media_type
    title.title = record.title
    title.original_title = record.original_title
    title.year = record.release_year
    title.runtime = record.runtime
    title.plot_summary = record.plot_summary
    title.poster_url = record.poster_url
    title.tmdb_rating = record.tmdb_rating
    title.vote_count = record.vote_count
    title.language = record.language
    title.country = record.country
    title.director = record.director

    await session.flush()  # ensures title.id is set

    # --- Genres: wipe association rows, re-insert --------------------------
    # Direct SQL avoids lazy-loading the genres relationship
    await session.execute(
        delete(title_genres_table).where(title_genres_table.c.title_id == title.id)
    )
    for gid, gname in zip(record.genre_tmdb_ids, record.genres):
        genre = await _get_or_create_genre(session, gid, gname)
        await session.execute(
            insert(title_genres_table).values(title_id=title.id, genre_id=genre.id)
        )

    # --- Cast: delete old rows, insert fresh -------------------------------
    await session.execute(delete(CastMember).where(CastMember.title_id == title.id))
    for entry in record.cast:
        session.add(
            CastMember(
                title_id=title.id,
                person_tmdb_id=entry.person_tmdb_id,
                name=entry.name,
                character_name=entry.character,
                cast_order=entry.order,
            )
        )

    return title
