from __future__ import annotations

import pytest

from backend.ingestion.normalizer import normalize_movie, normalize_tv


MOVIE_RAW = {
    "id": 278,
    "title": "The Shawshank Redemption",
    "original_title": "The Shawshank Redemption",
    "overview": "Two imprisoned men bond over a number of years.",
    "release_date": "1994-09-23",
    "genre_ids": [18, 80],
    "vote_average": 8.7,
    "vote_count": 24000,
    "poster_path": "/q6y0Go1tsGEsmtFryDOJo3dEmqu.jpg",
    "original_language": "en",
}

MOVIE_DETAILS = {
    "id": 278,
    "runtime": 142,
    "genres": [{"id": 18, "name": "Drama"}, {"id": 80, "name": "Crime"}],
    "production_countries": [{"iso_3166_1": "US", "name": "United States"}],
}

MOVIE_CREDITS = {
    "cast": [
        {"id": 73421, "name": "Tim Robbins", "character": "Andy Dufresne", "order": 0},
        {"id": 1219, "name": "Morgan Freeman", "character": "Ellis Boyd 'Red' Redding", "order": 1},
    ],
    "crew": [
        {"id": 4762, "name": "Frank Darabont", "job": "Director", "department": "Directing"},
    ],
}

TV_RAW = {
    "id": 1396,
    "name": "Breaking Bad",
    "original_name": "Breaking Bad",
    "overview": "A chemistry teacher diagnosed with cancer.",
    "first_air_date": "2008-01-20",
    "genre_ids": [18, 80],
    "vote_average": 9.5,
    "vote_count": 13000,
    "poster_path": "/ztkUQFLlC19CCMYHW9o1zWhJRNq.jpg",
    "original_language": "en",
}

TV_DETAILS = {
    "id": 1396,
    "episode_run_time": [45],
    "genres": [{"id": 18, "name": "Drama"}, {"id": 80, "name": "Crime"}],
    "created_by": [{"id": 66633, "name": "Vince Gilligan"}],
    "origin_country": ["US"],
}

TV_CREDITS = {
    "cast": [
        {"id": 17419, "name": "Bryan Cranston", "character": "Walter White", "order": 0},
    ],
    "crew": [],
}


def test_normalize_movie_basic_fields():
    record = normalize_movie(MOVIE_RAW, MOVIE_DETAILS, MOVIE_CREDITS)
    assert record.tmdb_id == 278
    assert record.media_type == "movie"
    assert record.title == "The Shawshank Redemption"
    assert record.release_year == 1994
    assert record.runtime == 142
    assert record.language == "en"
    assert record.country == "US"


def test_normalize_movie_genres():
    record = normalize_movie(MOVIE_RAW, MOVIE_DETAILS, MOVIE_CREDITS)
    assert "Drama" in record.genres
    assert "Crime" in record.genres
    assert 18 in record.genre_tmdb_ids


def test_normalize_movie_director():
    record = normalize_movie(MOVIE_RAW, MOVIE_DETAILS, MOVIE_CREDITS)
    assert record.director == "Frank Darabont"


def test_normalize_movie_cast():
    record = normalize_movie(MOVIE_RAW, MOVIE_DETAILS, MOVIE_CREDITS)
    assert len(record.cast) == 2
    assert record.cast[0].name == "Tim Robbins"
    assert record.cast[0].character == "Andy Dufresne"
    assert record.cast[0].person_tmdb_id == 73421


def test_normalize_movie_poster_url():
    record = normalize_movie(MOVIE_RAW, MOVIE_DETAILS, MOVIE_CREDITS)
    assert record.poster_url is not None
    assert record.poster_url.startswith("https://image.tmdb.org")


def test_normalize_movie_no_details():
    """Should still produce a valid record using discover data alone."""
    record = normalize_movie(MOVIE_RAW)
    assert record.tmdb_id == 278
    assert record.title == "The Shawshank Redemption"
    assert record.runtime is None
    assert record.director is None
    assert len(record.cast) == 0
    # Genres come from ALL_GENRE_IDS fallback
    assert "Drama" in record.genres


def test_normalize_tv_basic_fields():
    record = normalize_tv(TV_RAW, TV_DETAILS, TV_CREDITS)
    assert record.tmdb_id == 1396
    assert record.media_type == "tv"
    assert record.title == "Breaking Bad"
    assert record.release_year == 2008
    assert record.runtime == 45


def test_normalize_tv_creator():
    record = normalize_tv(TV_RAW, TV_DETAILS, TV_CREDITS)
    assert record.director == "Vince Gilligan"


def test_normalize_tv_rating():
    record = normalize_tv(TV_RAW, TV_DETAILS, TV_CREDITS)
    assert record.tmdb_rating == 9.5
    assert record.vote_count == 13000
