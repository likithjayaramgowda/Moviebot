from __future__ import annotations

import pytest

from backend.indexing.structured import upsert_title
from backend.ingestion.normalizer import CastEntry, MasterRecord


# ---- Fixtures ---------------------------------------------------------------

def _make_record(
    tmdb_id: int,
    title: str,
    year: int,
    rating: float,
    genres: list[str],
    genre_ids: list[int],
    media_type: str = "movie",
    director: str | None = None,
    cast: list[CastEntry] | None = None,
) -> MasterRecord:
    return MasterRecord(
        tmdb_id=tmdb_id,
        media_type=media_type,
        title=title,
        original_title=title,
        release_year=year,
        runtime=120,
        genres=genres,
        genre_tmdb_ids=genre_ids,
        cast=cast or [],
        director=director,
        plot_summary=f"Plot of {title}",
        poster_url=None,
        tmdb_rating=rating,
        vote_count=1000,
        language="en",
        country="US",
    )


SAMPLE_TITLES = [
    _make_record(1, "Inception", 2010, 8.8, ["Action", "Science Fiction"], [28, 878], director="Christopher Nolan",
                 cast=[CastEntry(500, "Leonardo DiCaprio", "Cobb", 0)]),
    _make_record(2, "The Godfather", 1972, 9.2, ["Drama", "Crime"], [18, 80], director="Francis Ford Coppola"),
    _make_record(3, "Parasite", 2019, 8.5, ["Drama", "Thriller"], [18, 53], director="Bong Joon-ho"),
    _make_record(4, "Breaking Bad", 2008, 9.5, ["Drama", "Crime"], [18, 80], media_type="tv",
                 director="Vince Gilligan"),
    _make_record(5, "The Wire", 2002, 9.3, ["Drama", "Crime"], [18, 80], media_type="tv"),
]


@pytest.fixture
async def seeded_client(test_client, test_session):
    """Test client with sample titles in the DB."""
    for record in SAMPLE_TITLES:
        await upsert_title(test_session, record)
    await test_session.commit()
    return test_client


# ---- /health ----------------------------------------------------------------


async def test_health(test_client):
    resp = await test_client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


# ---- /api/search ------------------------------------------------------------


async def test_search_returns_all(seeded_client):
    resp = await seeded_client.get("/api/search")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 5
    assert len(data["results"]) == 5


async def test_search_filter_by_type_movie(seeded_client):
    resp = await seeded_client.get("/api/search?type=movie")
    data = resp.json()
    assert data["total"] == 3
    assert all(r["media_type"] == "movie" for r in data["results"])


async def test_search_filter_by_type_tv(seeded_client):
    resp = await seeded_client.get("/api/search?type=tv")
    data = resp.json()
    assert data["total"] == 2


async def test_search_filter_by_genre(seeded_client):
    resp = await seeded_client.get("/api/search?genres=Science+Fiction")
    data = resp.json()
    assert data["total"] == 1
    assert data["results"][0]["title"] == "Inception"


async def test_search_filter_by_year_range(seeded_client):
    resp = await seeded_client.get("/api/search?year_min=2000&year_max=2015")
    data = resp.json()
    titles = {r["title"] for r in data["results"]}
    assert "Inception" in titles
    assert "Breaking Bad" in titles
    assert "The Godfather" not in titles


async def test_search_filter_by_rating(seeded_client):
    resp = await seeded_client.get("/api/search?rating_min=9.0")
    data = resp.json()
    assert data["total"] == 3
    assert all(r["tmdb_rating"] >= 9.0 for r in data["results"])


async def test_search_filter_cast_name(seeded_client):
    resp = await seeded_client.get("/api/search?cast_name=DiCaprio")
    data = resp.json()
    assert data["total"] == 1
    assert data["results"][0]["title"] == "Inception"


async def test_search_filter_director(seeded_client):
    resp = await seeded_client.get("/api/search?director=Nolan")
    data = resp.json()
    assert data["total"] == 1
    assert data["results"][0]["title"] == "Inception"


async def test_search_pagination(seeded_client):
    resp = await seeded_client.get("/api/search?page=1&page_size=2")
    data = resp.json()
    assert data["total"] == 5
    assert data["total_pages"] == 3
    assert len(data["results"]) == 2


async def test_search_sort_by_year_asc(seeded_client):
    resp = await seeded_client.get("/api/search?sort_by=year&sort_order=asc")
    data = resp.json()
    years = [r["year"] for r in data["results"] if r["year"]]
    assert years == sorted(years)


# ---- /api/genres ------------------------------------------------------------


async def test_list_genres(seeded_client):
    resp = await seeded_client.get("/api/genres")
    assert resp.status_code == 200
    genres = resp.json()
    names = {g["name"] for g in genres}
    assert "Drama" in names
    assert "Crime" in names


# ---- /api/titles/{id} -------------------------------------------------------


async def test_get_title(seeded_client):
    resp = await seeded_client.get("/api/titles/1")
    assert resp.status_code == 200
    data = resp.json()
    assert data["title"] == "Inception"
    assert data["director"] == "Christopher Nolan"
    assert len(data["cast"]) == 1


async def test_get_title_not_found(seeded_client):
    resp = await seeded_client.get("/api/titles/99999")
    assert resp.status_code == 404
