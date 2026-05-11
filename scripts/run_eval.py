"""
run_eval.py — Evaluate vector search quality against a hand-crafted query set.

Usage:
    python scripts/run_eval.py [options]

Options:
    --queries PATH    Path to queries JSON (default: eval/queries.json)
    --top-k N         Titles to retrieve per query (default: 10)
    --verbose         Print per-query details
    --log-level       DEBUG | INFO | WARNING (default: WARNING)

Exit criterion: avg recall@K ≥ 0.60

The script queries ChromaDB directly (vector-only, no intent extraction, no filters).
Run after: scripts/run_ingestion.py → scripts/run_enrichment.py → scripts/run_indexing.py
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

EVAL_QUERIES_PATH = Path(__file__).parent.parent / "eval" / "queries.json"
PASS_THRESHOLD = 0.60


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Evaluate semantic vector search quality")
    p.add_argument("--queries", type=Path, default=EVAL_QUERIES_PATH)
    p.add_argument("--top-k", type=int, default=10)
    p.add_argument("--verbose", action="store_true")
    p.add_argument("--log-level", default="WARNING",
                   choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    return p.parse_args()


def _bar(recall: float, width: int = 20) -> str:
    filled = round(recall * width)
    return "#" * filled + "-" * (width - filled)


def main() -> None:
    args = parse_args()
    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format="%(asctime)s %(levelname)s %(message)s",
    )
    logging.getLogger("sentence_transformers").setLevel(logging.ERROR)
    logging.getLogger("chromadb").setLevel(logging.ERROR)

    from backend.common.config import get_settings
    from backend.indexing.vector import VectorIndex

    settings = get_settings()
    index = VectorIndex(settings.chroma_persist_dir)

    total_docs = index.count()
    if total_docs == 0:
        print("ERROR: ChromaDB collection is empty. Run scripts/run_indexing.py first.")
        sys.exit(1)

    print(f"Collection: {total_docs} vectors indexed")
    print(f"Top-K: {args.top_k}\n")

    # Load eval queries
    queries = json.loads(args.queries.read_text(encoding="utf-8"))

    # Get all indexed title IDs once
    indexed_ids = index.all_title_ids()
    print(f"Unique titles indexed: {len(indexed_ids)}\n")

    results = []

    for q in queries:
        qid = q["id"]
        query_text = q["query"]
        expected = set(q["expected_tmdb_ids"])

        # Which expected titles are actually indexed?
        in_index = expected & indexed_ids
        if not in_index:
            if args.verbose:
                print(f"[{qid}] SKIP - none of {expected} are indexed yet")
            results.append({
                "id": qid,
                "query": query_text,
                "recall": None,
                "expected_in_index": 0,
                "expected_total": len(expected),
                "retrieved": [],
            })
            continue

        # Search
        top_titles = index.search(query_text, top_k=args.top_k)
        top_ids = {tid for tid, _ in top_titles}

        hits = in_index & top_ids
        recall = len(hits) / len(in_index)

        result = {
            "id": qid,
            "query": query_text,
            "recall": recall,
            "expected_in_index": len(in_index),
            "expected_total": len(expected),
            "hits": sorted(hits),
            "missed": sorted(in_index - top_ids),
            "top10": [(tid, round(score, 4)) for tid, score in top_titles],
        }
        results.append(result)

        if args.verbose:
            status = "PASS" if recall >= PASS_THRESHOLD else "FAIL"
            print(f"[{qid}] {status} recall@{args.top_k}={recall:.2f}  {_bar(recall)}")
            print(f"       Query : {query_text}")
            print(f"       Expected in index : {sorted(in_index)}")
            print(f"       Hits  : {sorted(hits)}")
            print(f"       Missed: {sorted(in_index - top_ids)}")
            print(f"       Top-{args.top_k}: {[tid for tid, _ in top_titles]}")
            print()

    # Aggregate
    valid = [r for r in results if r["recall"] is not None]
    skipped = len(results) - len(valid)

    if not valid:
        print("No queries could be evaluated (no expected titles are indexed).")
        print("Run ingestion → enrichment → indexing first.")
        sys.exit(1)

    avg_recall = sum(r["recall"] for r in valid) / len(valid)
    passed = sum(1 for r in valid if r["recall"] >= PASS_THRESHOLD)

    print("=" * 60)
    print(f"Queries evaluated : {len(valid)} / {len(results)}"
          + (f"  ({skipped} skipped — titles not indexed)" if skipped else ""))
    print(f"Queries >= {PASS_THRESHOLD:.0%} recall : {passed} / {len(valid)}")
    print(f"Average Recall@{args.top_k}  : {avg_recall:.4f}  {_bar(avg_recall)}")
    print()

    criterion_met = avg_recall >= PASS_THRESHOLD
    symbol = "[PASS]" if criterion_met else "[FAIL]"
    print(f"EXIT CRITERION  recall@{args.top_k} >= {PASS_THRESHOLD:.0%} : "
          f"{avg_recall:.4f}  {symbol}")

    if not criterion_met:
        print("\nTo improve: iterate on the enrichment prompt in "
              "backend/enrichment/extractor.py, then re-run enrichment "
              "(--force) and re-index (--rebuild).")

    sys.exit(0 if criterion_met else 1)


if __name__ == "__main__":
    main()
