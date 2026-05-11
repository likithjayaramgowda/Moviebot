from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class UncertaintyFlag(BaseModel):
    field: str
    interpretation: str
    alternatives: list[str]


class HardFilters(BaseModel):
    genres: list[str] = Field(default_factory=list)
    year_min: int | None = None
    year_max: int | None = None
    rating_min: float | None = None
    content_type: Literal["movie", "tv"] | None = None
    cast_includes: list[str] = Field(default_factory=list)
    director_includes: list[str] = Field(default_factory=list)
    language: str | None = None

    def is_empty(self) -> bool:
        return (
            not self.genres
            and self.year_min is None
            and self.year_max is None
            and self.rating_min is None
            and self.content_type is None
            and not self.cast_includes
            and not self.director_includes
            and self.language is None
        )


class IntentSchema(BaseModel):
    hard_filters: HardFilters = Field(default_factory=HardFilters)
    semantic_intent: str = ""
    uncertainty_flags: list[UncertaintyFlag] = Field(default_factory=list)


class MatchedElement(BaseModel):
    element_type: str  # theme | character | setting | device | tone
    text: str
    saliency: float
    similarity: float


class HybridResult(BaseModel):
    tmdb_id: int
    title: str
    year: int | None
    tmdb_rating: float | None
    vote_count: int
    poster_url: str | None
    media_type: str
    genres: list[str]
    plot_summary: str | None
    director: str | None
    final_score: float
    vector_score: float
    filter_bonus: float
    matched_elements: list[MatchedElement]
