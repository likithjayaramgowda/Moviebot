# Eval Methodology — Phase 2 Vector Search

## Overview

`scripts/run_eval.py` evaluates raw vector search quality against a hand-crafted query set.
It queries ChromaDB directly — no intent extraction, no filters, no hybrid routing.
This isolates the quality of the enrichment + embedding layer from the retrieval layer.

## Metric: Recall@K

For each query:

```
recall@K = |expected_titles_in_top_K ∩ expected_titles_in_index| / |expected_titles_in_index|
```

- Titles not yet indexed are excluded from both numerator and denominator.
  A query where *none* of its expected titles are indexed is skipped entirely.
- **K = 10** (default).
- **Pass threshold: 0.60** (average across all non-skipped queries).

## Query Set

`eval/queries.json` — 15 hand-crafted queries, each with:
- `id`: stable identifier (q01–q15)
- `query`: natural-language search string (used verbatim as the embedding input)
- `expected_tmdb_ids`: list of title IDs that *should* appear in top-K
- `notes`: human-readable title names for reference

Queries cover: wrongful imprisonment, heist, non-linear narrative, post-apocalyptic,
coming-of-age, organized crime, psychological thriller, AI consciousness, war trauma,
space exploration, mental illness, vigilante, obsessive love, survival, systemic injustice.

## Phase 2 Result (2026-05-05)

```
Collection: 729 vectors  |  55 titles indexed
Queries evaluated: 14 / 15  (1 skipped — Stand By Me + Breakfast Club not in TMDB top-rated catalog)
Queries >= 60% recall: 10 / 14
Average Recall@10: 0.7857   [PASS]
```

| Query | Recall | Notes |
|-------|--------|-------|
| q01 wrongful imprisonment + redemption | 1.00 | Shawshank, Green Mile both hit |
| q02 heist team in a city | 0.50 | Heat hit; Inception missed |
| q03 non-linear storytelling + memory | 0.00 | Memento + Pulp Fiction both missed |
| q04 post-apocalyptic found family | 1.00 | Mad Max: Fury Road hit |
| q05 coming of age friendship | SKIP | Stand By Me / Breakfast Club not in catalog |
| q06 organized crime family loyalty | 1.00 | Godfather I+II + GoodFellas all hit |
| q07 psychological thriller unreliable narrator | 1.00 | Memento + Shutter Island hit |
| q08 AI consciousness | 0.50 | Her hit; Ex Machina missed |
| q09 war moral corruption | 0.67 | Apocalypse Now + FMJ hit; Jaws (578) mismatch |
| q10 space exploration isolation | 1.00 | Interstellar + The Martian hit |
| q11 tormented mind mental illness | 1.00 | A Beautiful Mind + Shutter Island hit |
| q12 vigilante vs corrupt system | 1.00 | Dark Knight + V for Vendetta hit |
| q13 obsessive love destroying partners | 1.00 | Eternal Sunshine + Gone Girl hit |
| q14 survival hostile environment | 1.00 | Mad Max + The Martian hit |
| q15 corruption exposed by one person | 0.33 | Dark Knight hit; Shawshank + Green Mile missed |

## Known Issues

- **q03 (non-linear storytelling):** Memento and Pulp Fiction score well on the *psychological thriller*
  query (q07) but not on the narrative structure query. The enrichment prompt emphasises themes and
  characters over narrative devices. Possible fix: boost weight of `narrative_devices` in the
  embedding or add a separate narrative-devices search pass.

- **q09 ID mismatch:** TMDB ID 578 in this catalog is "Jaws", not "Platoon". The eval expected
  Platoon at 578. Platoon was not in the TMDB top-rated lists used by ingestion.

- **8 titles not in catalog:** Ocean's Eleven (161), Stand By Me (568), The Breakfast Club (9032),
  The Road (13190), Gravity (49047), Black Swan (107402), The Revenant (281957),
  Blade Runner 2049 (335984) — not in TMDB top-rated lists used by ingestion.

## Running

```bash
# Default (top-10, all queries)
python scripts/run_eval.py

# Verbose per-query breakdown
python scripts/run_eval.py --verbose

# Different K
python scripts/run_eval.py --top-k 5

# Exit code: 0 if avg recall >= 0.60, 1 otherwise
```
