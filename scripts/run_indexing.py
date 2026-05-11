"""
run_indexing.py — Index enriched titles into ChromaDB.

Usage:
    python scripts/run_indexing.py [options]

Options:
    --rebuild     Wipe the ChromaDB collection and re-index everything
    --limit N     Index at most N titles (useful for testing)
    --log-level   DEBUG | INFO | WARNING (default: INFO)

Flow:
    Read all Title rows with semantic_profile IS NOT NULL
    (and indexed_at IS NULL unless --rebuild)
    → explode each profile into per-element vectors
    → upsert into ChromaDB "semantic_elements" collection
    → mark titles with indexed_at timestamp
"""
from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Build ChromaDB vector index from enriched titles")
    p.add_argument("--rebuild", action="store_true",
                   help="Wipe collection and re-index all enriched titles")
    p.add_argument("--limit", type=int, default=None)
    p.add_argument("--log-level", default="INFO",
                   choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    return p.parse_args()


async def main() -> None:
    args = parse_args()
    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
        datefmt="%H:%M:%S",
    )
    logging.getLogger("sentence_transformers").setLevel(logging.WARNING)
    logging.getLogger("chromadb").setLevel(logging.WARNING)

    from sqlalchemy import select

    from backend.common.config import get_settings
    from backend.common.db import create_all, get_session
    from backend.enrichment.models import SemanticProfile
    from backend.indexing.vector import VectorIndex
    from backend.ingestion.models import Title

    settings = get_settings()
    Path("data").mkdir(exist_ok=True)
    await create_all()

    index = VectorIndex(settings.chroma_persist_dir)

    if args.rebuild:
        logging.getLogger(__name__).info("--rebuild: wiping existing collection")
        index.rebuild()

    # Fetch enriched titles
    async with get_session() as session:
        q = select(Title).where(Title.semantic_profile.isnot(None))
        if not args.rebuild:
            q = q.where(Title.indexed_at.is_(None))
        if args.limit:
            q = q.limit(args.limit)
        rows = (await session.execute(q)).scalars().all()

    logging.getLogger(__name__).info("Indexing %d titles…", len(rows))

    total_vectors = 0
    for i, title in enumerate(rows, 1):
        try:
            profile = SemanticProfile.model_validate(title.semantic_profile)
            n = index.add_profile(title.tmdb_id, title.title, title.year, profile)
            total_vectors += n
        except Exception as exc:
            logging.getLogger(__name__).warning(
                "Skipping tmdb_id=%s (%s): %s", title.tmdb_id, title.title, exc
            )
            continue

        # Mark as indexed
        async with get_session() as session:
            t = await session.get(Title, title.id)
            if t:
                t.indexed_at = datetime.utcnow()
                await session.commit()

        if i % 50 == 0:
            logging.getLogger(__name__).info(
                "%d/%d titles — %d vectors so far", i, len(rows), total_vectors
            )

    print(
        f"\nDone.  titles_indexed={len(rows)}  "
        f"total_vectors={total_vectors}  "
        f"collection_size={index.count()}"
    )


if __name__ == "__main__":
    asyncio.run(main())
