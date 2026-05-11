from __future__ import annotations

from backend.ingestion.tmdb_client import POSTER_BASE
from backend.common.vocabularies import ALL_GENRE_IDS

MAX_CAST = 20  # top-N cast members to store per title


class CastEntry:
    __slots__ = ("person_tmdb_id", "name", "character", "order")

    def __init__(
        self,
        person_tmdb_id: int | None,
        name: str,
        character: str | None,
        order: int,
    ) -> None:
        self.person_tmdb_id = person_tmdb_id
        self.name = name
        self.character = character
        self.order = order


class MasterRecord:
    """Clean, normalised representation of one movie or TV series."""

    __slots__ = (
        "tmdb_id",
        "media_type",
        "title",
        "original_title",
        "release_year",
        "runtime",
        "genres",
        "genre_tmdb_ids",
        "cast",
        "director",
        "plot_summary",
        "poster_url",
        "tmdb_rating",
        "vote_count",
        "language",
        "country",
    )

    def __init__(
        self,
        *,
        tmdb_id: int,
        media_type: str,
        title: str,
        original_title: str | None,
        release_year: int | None,
        runtime: int | None,
        genres: list[str],
        genre_tmdb_ids: list[int],
        cast: list[CastEntry],
        director: str | None,
        plot_summary: str | None,
        poster_url: str | None,
        tmdb_rating: float | None,
        vote_count: int,
        language: str | None,
        country: str | None,
    ) -> None:
        self.tmdb_id = tmdb_id
        self.media_type = media_type
        self.title = title
        self.original_title = original_title
        self.release_year = release_year
        self.runtime = runtime
        self.genres = genres
        self.genre_tmdb_ids = genre_tmdb_ids
        self.cast = cast
        self.director = director
        self.plot_summary = plot_summary
        self.poster_url = poster_url
        self.tmdb_rating = tmdb_rating
        self.vote_count = vote_count
        self.language = language
        self.country = country


def _year_from_date(date_str: str | None) -> int | None:
    if date_str and len(date_str) >= 4:
        try:
            return int(date_str[:4])
        except ValueError:
            pass
    return None


def _poster_url(path: str | None) -> str | None:
    return f"{POSTER_BASE}{path}" if path else None


def _extract_genres(raw: dict, details: dict | None) -> tuple[list[str], list[int]]:
    """Return (names, tmdb_ids). Details takes priority over raw genre_ids fallback."""
    if details and details.get("genres"):
        genres_raw = details["genres"]
        names = [g["name"] for g in genres_raw]
        ids = [g["id"] for g in genres_raw]
        return names, ids
    # Fallback: map genre_ids from discover/top_rated response
    ids = raw.get("genre_ids", [])
    names = [ALL_GENRE_IDS[gid] for gid in ids if gid in ALL_GENRE_IDS]
    return names, ids


def _extract_cast(credits: dict | None) -> list[CastEntry]:
    if not credits:
        return []
    return [
        CastEntry(
            person_tmdb_id=c.get("id"),
            name=c["name"],
            character=c.get("character") or None,
            order=c.get("order", idx),
        )
        for idx, c in enumerate(credits.get("cast", [])[:MAX_CAST])
    ]


def normalize_movie(
    raw: dict,
    details: dict | None = None,
    credits: dict | None = None,
) -> MasterRecord:
    genres, genre_ids = _extract_genres(raw, details)

    director: str | None = None
    if credits:
        directors = [c["name"] for c in credits.get("crew", []) if c.get("job") == "Director"]
        director = directors[0] if directors else None

    runtime: int | None = None
    country: str | None = None
    if details:
        runtime = details.get("runtime") or None
        countries = details.get("production_countries", [])
        country = countries[0]["iso_3166_1"] if countries else None

    poster = _poster_url(raw.get("poster_path") or (details or {}).get("poster_path"))

    return MasterRecord(
        tmdb_id=raw["id"],
        media_type="movie",
        title=raw.get("title") or raw.get("name") or "",
        original_title=raw.get("original_title"),
        release_year=_year_from_date(raw.get("release_date")),
        runtime=runtime,
        genres=genres,
        genre_tmdb_ids=genre_ids,
        cast=_extract_cast(credits),
        director=director,
        plot_summary=raw.get("overview") or None,
        poster_url=poster,
        tmdb_rating=raw.get("vote_average") or None,
        vote_count=raw.get("vote_count", 0),
        language=raw.get("original_language"),
        country=country,
    )


def normalize_tv(
    raw: dict,
    details: dict | None = None,
    credits: dict | None = None,
) -> MasterRecord:
    genres, genre_ids = _extract_genres(raw, details)

    # Creator / director equivalent for TV
    director: str | None = None
    if details and details.get("created_by"):
        director = details["created_by"][0].get("name")
    elif credits:
        directors = [c["name"] for c in credits.get("crew", []) if c.get("job") == "Director"]
        director = directors[0] if directors else None

    runtime: int | None = None
    country: str | None = None
    if details:
        runtimes = details.get("episode_run_time", [])
        runtime = runtimes[0] if runtimes else None
        origins = details.get("origin_country", [])
        country = origins[0] if origins else None

    poster = _poster_url(raw.get("poster_path") or (details or {}).get("poster_path"))
    date = raw.get("first_air_date") or (details or {}).get("first_air_date")

    return MasterRecord(
        tmdb_id=raw["id"],
        media_type="tv",
        title=raw.get("name") or raw.get("title") or "",
        original_title=raw.get("original_name"),
        release_year=_year_from_date(date),
        runtime=runtime,
        genres=genres,
        genre_tmdb_ids=genre_ids,
        cast=_extract_cast(credits),
        director=director,
        plot_summary=raw.get("overview") or None,
        poster_url=poster,
        tmdb_rating=raw.get("vote_average") or None,
        vote_count=raw.get("vote_count", 0),
        language=raw.get("original_language"),
        country=country,
    )
