"""
run_enrichment.py — Enrich titles with LLM-extracted semantic profiles.

Usage:
    python scripts/run_enrichment.py [options]

Options:
    --provider        openrouter | groq  (default: openrouter)
    --limit N         Process at most N titles per run (default: all pending)
    --resume / --no-resume
                      Skip titles already enriched (default: --resume)
    --force           Re-enrich even if enriched_at is already set
    --rpm N           Groq RPM (only used with --provider groq; default 14)
    --title-id TMDB_ID  Enrich a single title by TMDB ID
    --usage           Print today's OpenRouter per-model request counts and exit
    --log-level       DEBUG | INFO | WARNING (default: INFO)

Examples:
    # Quick smoke test — enrich 5 titles (OpenRouter, default)
    python scripts/run_enrichment.py --limit 5

    # Full resumable run
    python scripts/run_enrichment.py

    # Use Groq instead
    python scripts/run_enrichment.py --provider groq

    # Show today's OpenRouter usage
    python scripts/run_enrichment.py --usage

    # Re-enrich a single title
    python scripts/run_enrichment.py --title-id 278 --force
"""
from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="LLM enrichment pipeline")
    p.add_argument("--provider", choices=["openrouter", "groq"], default="openrouter",
                   help="LLM provider (default: openrouter)")
    p.add_argument("--limit", type=int, default=None, help="Max titles to process")
    p.add_argument("--resume", action=argparse.BooleanOptionalAction, default=True,
                   help="Skip already-enriched titles (default: --resume)")
    p.add_argument("--force", action="store_true", help="Re-enrich even if already done")
    p.add_argument("--rpm", type=int, default=14,
                   help="Groq API RPM (only with --provider groq; default 14)")
    p.add_argument("--title-id", type=int, default=None, help="Single TMDB ID to enrich")
    p.add_argument("--usage", action="store_true",
                   help="Print today's OpenRouter usage counts and exit")
    p.add_argument("--log-level", default="INFO",
                   choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    return p.parse_args()


async def show_usage() -> None:
    from backend.enrichment.openrouter_client import (
        FREE_MODELS,
        OpenRouterEnrichmentClient,
        _DAILY_CAP_PER_MODEL,
    )
    from backend.common.config import get_settings

    settings = get_settings()
    if not settings.openrouter_api_key:
        print("OPENROUTER_API_KEY not set in .env")
        return

    client = OpenRouterEnrichmentClient(settings.openrouter_api_key)
    used = await client.daily_usage()
    remaining = await client.remaining_today()

    print("OpenRouter daily usage (UTC today):")
    print(f"  {'Model':<45}  {'Used':>6}  {'Remaining':>9}")
    print("  " + "-" * 65)
    for m in FREE_MODELS:
        short = m.split("/")[-1]
        u = used.get(m, 0)
        r = remaining.get(m, _DAILY_CAP_PER_MODEL)
        bar_filled = round(u / _DAILY_CAP_PER_MODEL * 20)
        bar = "#" * bar_filled + "-" * (20 - bar_filled)
        print(f"  {short:<45}  {u:>6}  {r:>9}  [{bar}]")


async def main() -> None:
    args = parse_args()
    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
        datefmt="%H:%M:%S",
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("openai").setLevel(logging.WARNING)

    if args.usage:
        await show_usage()
        return

    from backend.enrichment.pipeline import run_enrichment

    counts = await run_enrichment(
        provider=args.provider,
        limit=args.limit,
        resume=args.resume,
        rpm=args.rpm,
        force=args.force,
        title_id=args.title_id,
    )
    print(
        f"\nDone.  enriched={counts['enriched']}  "
        f"cached={counts['cached']}  "
        f"failed={counts['failed']}  "
        f"skipped={counts['skipped']}"
    )


if __name__ == "__main__":
    asyncio.run(main())
