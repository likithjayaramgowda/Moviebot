from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Table,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.common.db import Base

# Pure join table — no extra columns
title_genres_table = Table(
    "title_genres",
    Base.metadata,
    Column("title_id", Integer, ForeignKey("titles.id", ondelete="CASCADE"), primary_key=True),
    Column("genre_id", Integer, ForeignKey("genres.id", ondelete="CASCADE"), primary_key=True),
)


class Genre(Base):
    __tablename__ = "genres"

    id: Mapped[int] = mapped_column(primary_key=True)
    tmdb_genre_id: Mapped[int] = mapped_column(Integer, unique=True, index=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)

    titles: Mapped[list[Title]] = relationship(
        secondary=title_genres_table, back_populates="genres"
    )


class Title(Base):
    __tablename__ = "titles"
    __table_args__ = (
        Index("ix_titles_year_rating", "year", "tmdb_rating"),
        Index("ix_titles_media_type", "media_type"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    tmdb_id: Mapped[int] = mapped_column(Integer, unique=True, index=True)
    media_type: Mapped[str] = mapped_column(String(10))  # "movie" | "tv"
    title: Mapped[str] = mapped_column(String(500), index=True)
    original_title: Mapped[str | None] = mapped_column(String(500), nullable=True)
    year: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    runtime: Mapped[int | None] = mapped_column(Integer, nullable=True)
    plot_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    poster_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    tmdb_rating: Mapped[float | None] = mapped_column(Float, nullable=True, index=True)
    vote_count: Mapped[int] = mapped_column(Integer, default=0)
    language: Mapped[str | None] = mapped_column(String(10), nullable=True)
    country: Mapped[str | None] = mapped_column(String(200), nullable=True)
    director: Mapped[str | None] = mapped_column(String(500), nullable=True, index=True)

    # Phase 2+ enrichment fields
    semantic_profile: Mapped[Any] = mapped_column(JSON, nullable=True, default=None)
    enriched_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    indexed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    genres: Mapped[list[Genre]] = relationship(
        secondary=title_genres_table, back_populates="titles"
    )
    cast_members: Mapped[list[CastMember]] = relationship(
        back_populates="title", cascade="all, delete-orphan"
    )


class CastMember(Base):
    __tablename__ = "cast_members"

    id: Mapped[int] = mapped_column(primary_key=True)
    title_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("titles.id", ondelete="CASCADE"), index=True
    )
    person_tmdb_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(300), index=True)
    character_name: Mapped[str | None] = mapped_column(String(500), nullable=True)
    cast_order: Mapped[int] = mapped_column(Integer, default=0)

    title: Mapped[Title] = relationship(back_populates="cast_members")
