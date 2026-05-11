"""
deduper.py — Upsert logic keyed on TMDB ID.

Provides:
    async def upsert_title(session, title_record: TitleRecord) -> Title
        - If tmdb_id already exists in SQLite: update mutable fields (rating, vote_count)
        - If new: insert and return ORM instance
        - Never creates duplicate rows

Also handles genre upsert (get-or-create by name).
"""
from __future__ import annotations


# Implemented in Phase 1.
