# Architecture Notes

## Data flow

```
TMDB API
   │
   ▼
[Layer 1: Ingestion]
  tmdb_client.py      → raw JSON pages (movies + series)
  normalizer.py       → TitleRecord (pydantic)
  deduper.py          → upsert by tmdb_id
  → SQLite Title table (metadata only)
   │
   ▼
[Layer 2: Enrichment]
  prompt_builder.py   → structured extraction prompt
  LLMClient           → Gemini 2.0 Flash (or Groq fallback)
  response_parser.py  → SemanticProfile (pydantic)
  → SemanticProfile stored as JSON column on Title row
   │
   ▼
[Layer 3: Dual Indexing]
  SQLite              → filterable metadata (genre, year, rating, cast, …)
  embedder.py         → all-MiniLM-L6-v2 sentence-transformers
  vector_writer.py    → ChromaDB "semantic_elements" collection
                         one doc per element (theme, character, setting,
                         narrative device, tone), metadata:
                         {title_id, element_type, saliency, source_type}
   │
   ▼
[Layer 4: Query Orchestration]
  intent_extractor.py → LLM: NL query → QueryPlan
                         hard filters: genre="Sci-Fi", year_gte=2010
                         soft intents: ["hopeful first contact", "isolation"]
  hybrid.py           → selectivity check → route decision
  filter_retriever.py → SQLAlchemy WHERE clause → candidate title IDs
  vector_retriever.py → ChromaDB ANN per soft intent phrase
  ranker.py           → fuse: vector_sim × saliency + filter_match_bonus
   │
   ▼
[Layer 5: API / Frontend]
  POST /search        → { query, results: HybridResult[] }
  POST /refine        → adjust chips, re-rank
  GET  /titles/{id}/profile → SemanticProfile for "why this match?"
  React dashboard     → chips, cards, explanations, facets
```

## Why per-element vectors?

A single embedding for the whole plot loses saliency differentiation. By embedding each theme separately (e.g., "grief as a barrier to love" vs "time dilation") and tagging it with a saliency score, the ranker can weight central themes higher than incidental ones. This also lets us match a query "films about isolation" specifically to titles where isolation is a *primary* theme (saliency > 0.7), not just mentioned.

## ChromaDB collection schema

Collection name: `semantic_elements`

Each document:
- `id`: `{tmdb_id}_{element_type}_{index}` (e.g. `550_theme_0`)
- `document`: the text of the semantic element (e.g. "fight club as a rejection of consumer masculinity")
- `metadata`:
  - `title_id`: int — TMDB ID
  - `element_type`: str — "theme" | "character" | "setting" | "device" | "tone"
  - `saliency`: float 0–1
  - `title_name`: str — for debug/display

## SQLite schema (key tables)

- `titles` — id, tmdb_id, media_type, title, year, rating, vote_count, overview, poster_path, semantic_profile (JSON), enriched_at
- `genres` — id, name
- `title_genres` — title_id, genre_id
- `cast_members` — id, title_id, person_tmdb_id, name, character, order
