"""
ingestion — Layer 1: pull raw title data from TMDB, normalize, dedupe, persist.

Modules:
    tmdb_client.py   Async TMDB API wrapper (popular movies/TV, search, details, credits)
    models.py        SQLAlchemy ORM models: Title, Genre, TitleGenre, CastMember
    normalizer.py    raw TMDB JSON → clean TitleRecord pydantic model
    deduper.py       upsert-by-tmdb-id logic; skip if already present
    pipeline.py      orchestrates fetch → normalize → dedupe → persist

Entry point: scripts/run_ingestion.py
"""
