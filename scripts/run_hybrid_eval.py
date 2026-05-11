"""
run_hybrid_eval.py — Evaluate end-to-end hybrid search via the live API.

Usage:
    python scripts/run_hybrid_eval.py [--api-url URL] [--top-k N] [--verbose]

Requires the backend to be running:
    uvicorn backend.api.main:app --reload

Exit criterion: >= 12 of the 15 eval queries return at least one expected title
in the first top-k results. Prints the actual count.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).parent.parent))

EVAL_QUERIES_PATH = Path(__file__).parent.parent / "eval" / "queries.json"
PASS_THRESHOLD_QUERIES = 12
TOP_K = 5


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Evaluate hybrid search end-to-end via API")
    p.add_argument("--api-url", default="http://localhost:8000/api/search")
    p.add_argument("--top-k", type=int, default=TOP_K)
    p.add_argument("--verbose", action="store_true")
    return p.parse_args()


def _bar(ratio: float, width: int = 20) -> str:
    filled = round(ratio * width)
    return "#" * filled + "." * (width - filled)


def main() -> None:
    args = parse_args()
    queries = json.loads(EVAL_QUERIES_PATH.read_text(encoding="utf-8"))

    passed = 0
    results = []

    with httpx.Client(timeout=30.0) as client:
        for q in queries:
            qid = q["id"]
            query_text = q["query"]
            expected = set(q["expected_tmdb_ids"])

            try:
                resp = client.get(
                    args.api_url,
                    params={"q": query_text, "page_size": args.top_k},
                )
                resp.raise_for_status()
                data = resp.json()
            except Exception as exc:
                print(f"[{qid}] ERROR: {exc}")
                results.append({"id": qid, "hit": False, "error": str(exc)})
                continue

            result_ids = {r["tmdb_id"] for r in data.get("results", [])}
            hit = bool(expected & result_ids)
            if hit:
                passed += 1

            results.append({
                "id": qid,
                "hit": hit,
                "expected": sorted(expected),
                "got": sorted(result_ids),
            })

            if args.verbose:
                status = "PASS" if hit else "FAIL"
                hits = sorted(expected & result_ids)
                print(f"[{qid}] {status}  query: {query_text[:60]}")
                if hit:
                    print(f"       Hit: {hits}")
                else:
                    print(f"       Expected: {sorted(expected)}  Got: {sorted(result_ids)}")

    print()
    print("=" * 60)
    print(f"Queries with expected title in top {args.top_k}: {passed} / {len(queries)}")
    print(f"[{_bar(passed / len(queries))}]")
    print()

    criterion_met = passed >= PASS_THRESHOLD_QUERIES
    symbol = "PASS" if criterion_met else "FAIL"
    print(f"EXIT CRITERION >= {PASS_THRESHOLD_QUERIES}/15: {symbol}  (got {passed})")

    sys.exit(0 if criterion_met else 1)


if __name__ == "__main__":
    main()
