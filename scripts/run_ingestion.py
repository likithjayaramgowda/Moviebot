"""
run_ingestion.py — CLI entry point for the TMDB ingestion pipeline.

Usage:
    python scripts/run_ingestion.py [options]

Options:
    --movie-pages   N   Pages of top-rated movies to fetch (default 50 = ~1000 movies)
    --tv-pages      N   Pages of top-rated TV to fetch (default 25 = ~500 shows)
    --concurrency   N   Parallel detail/credits requests (default 10)
    --skip-details      Skip detail+credits fetch; use basic discover data only (faster for dev)
    --log-level     LVL Logging level: DEBUG, INFO, WARNING (default INFO)
"""
from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from pathlib import Path

# Ensure project root is on sys.path when running as a script
sys.path.insert(0, str(Path(__file__).parent.parent))


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Ingest TMDB data into SQLite")
    p.add_argument("--movie-pages", type=int, default=50, help="Top-rated movie pages (20/page)")
    p.add_argument("--tv-pages", type=int, default=25, help="Top-rated TV pages (20/page)")
    p.add_argument("--concurrency", type=int, default=10, help="Parallel TMDB requests")
    p.add_argument("--skip-details", action="store_true", help="Skip detail/credits fetch")
    p.add_argument("--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    return p.parse_args()


async def main() -> None:
    args = parse_args()
    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
        datefmt="%H:%M:%S",
    )

    from backend.ingestion.pipeline import run_ingestion

    counts = await run_ingestion(
        movie_pages=args.movie_pages,
        tv_pages=args.tv_pages,
        concurrency=args.concurrency,
        skip_details=args.skip_details,
    )

    print(
        f"\nDone. movies={counts['movies']}  tv={counts['tv']}  errors={counts['errors']}"
    )


if __name__ == "__main__":
    asyncio.run(main())
