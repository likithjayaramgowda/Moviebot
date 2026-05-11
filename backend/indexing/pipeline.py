"""
pipeline.py — Indexing orchestration.

Flow:
    if --rebuild:
        chroma_client.delete_collection("semantic_elements")
    titles = query SQLite for titles where enriched_at IS NOT NULL
             (and indexed_at IS NULL unless --rebuild)
    embedder = get_embedder()
    collection = get_collection()
    for batch in chunks(titles, size=50):
        vector_writer.write_batch(batch, embedder, collection)
        sqlite_writer.mark_indexed(session, [t.tmdb_id for t in batch])
    commit
"""
from __future__ import annotations


# Implemented in Phase 3.
