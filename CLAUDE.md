# CLAUDE.md — Project context for Claude Code sessions

## What this project is

An AI-powered movie & series recommendation dashboard with **hybrid search**: structured metadata filters (genre, year, rating, cast) combined with concept-level semantic plot search powered by LLM-extracted semantic profiles and vector embeddings.

---

## Where things live

| Path | Purpose |
|------|---------|
| `backend/ingestion/` | Layer 1 — TMDB fetch, normalize, dedupe |
| `backend/enrichment/` | Layer 2 — Gemini LLM semantic profile extraction |
| `backend/indexing/` | Layer 3 — SQLite writer (structured.py) + ChromaDB vector writer |
| `backend/retrieval/` | Layer 4 — hybrid retrieval (filter-first / search-first) |
| `backend/query/` | Layer 4 — intent extraction, query plan builder |
| `backend/api/` | FastAPI app, routers (`search.py`, `titles.py`), dependencies |
| `backend/common/` | Config (pydantic-settings), DB session factory, LLM client factory, vocabularies |
| `frontend/src/` | React components, API client, types |
| `scripts/` | CLI pipeline entry points (run directly with `python scripts/…`) |
| `data/` | **gitignored** runtime data: `moviebot.db`, `chroma/`, `cache/` |
| `docs/` | Architecture notes, ADRs |

---

## Conventions

- **Type hints required** on all function signatures. Use `from __future__ import annotations` at the top of every Python file.
- **Async-first**: all FastAPI route handlers and database calls must be async. Use `httpx.AsyncClient` for outbound HTTP.
- **No lazy loading**: in async SQLAlchemy, never access ORM relationships without either `selectinload` in the query OR direct SQL on association tables. The upsert in `backend/indexing/structured.py` uses `delete()/insert()` directly on `title_genres_table` for this reason.
- **Ruff** for linting and formatting: `ruff check . && ruff format .`
- **pytest** for tests: `pytest` (async tests use `pytest-asyncio`, mode=auto).
- **pydantic-settings** for config — never use `os.getenv` directly; always read from `backend/common/config.py`.
- **Pydantic v2** models everywhere (not v1 compat shims).
- Frontend: TypeScript strict mode, no `any`, Tailwind utility classes only (no inline styles).
- Frontend state uses React `useState` + `useEffect` + `useCallback`. No external state library.

---

## Database schema (Phase 1)

- `titles` — tmdb_id (unique), media_type, title, year, runtime, plot_summary, poster_url, tmdb_rating, vote_count, language, country, director, semantic_profile (JSON, null until Phase 2)
- `genres` — tmdb_genre_id (unique), name
- `title_genres` — pure join table (title_id FK, genre_id FK)
- `cast_members` — title_id FK, person_tmdb_id, name, character_name, cast_order

Indexes: `ix_titles_year_rating`, `ix_titles_media_type`, `ix_titles_tmdb_id`, `ix_cast_members_name`

---

## Key architectural decisions (Phase 1)

**Dedup approach**: keyed on `tmdb_id` (TMDB's canonical unique ID). Re-running ingestion calls `upsert_title()` which updates mutable fields in place — no duplicates possible. Entity resolution beyond TMDB ID is not needed since TMDB itself deduplicates.

**Genre M2M sync**: `upsert_title()` deletes all `title_genres` rows for a title, then re-inserts. Avoids lazy-loading the genres relationship in async context. Same pattern for `cast_members`.

**Director field**: for movies, extracted from credits where `job="Director"`. For TV, extracted from `created_by[0]` in show details. Stored as a plain string on the `Title` row (not normalized into a separate table) — sufficient for Phase 1 filter.

---

## LLM providers — split by use case

### Enrichment (Phase 2) — OpenRouter free tier (default), Groq fallback

**Default:** `backend/enrichment/openrouter_client.py` — `OpenRouterEnrichmentClient`  
Uses OpenAI-compatible API at `https://openrouter.ai/api/v1` with model rotation:
- `meta-llama/llama-3.3-70b-instruct:free`
- `nousresearch/hermes-3-llama-3.1-405b:free`

**Rotation logic:** models tried in order; 404s marked dead for the session; 429s trigger fallback to next model plus 65s backoff. Per-model rate limiter: 8s between requests (~7.5 RPM, under the 8 RPM free-tier cap). Daily cap tracked in `data/cache/openrouter_usage.json`.

**Fallback:** `--provider groq` uses Groq `llama-3.3-70b-versatile` (100K TPD free tier).

**Note on OpenRouter free tier reliability:** The `:free` models on OpenRouter route through upstream providers (Venice AI) that can experience congestion and return 429 "temporarily rate-limited upstream". This is an availability issue, not an account rate-limit issue. If all models fail for extended periods, switch to `--provider groq` or try again at off-peak hours (late night UTC).

### Phase 3 intent extraction — Groq

`backend/query/_phase3_draft/intent_extractor.py` targets Groq `llama-3.1-8b-instant` (low latency per-query). Quarantined until Phase 3 begins.

### Adding a new provider

Add a new `EnrichmentClient` subclass in `backend/enrichment/llm_client.py` (for Groq-style) or a new file (for others). Do not sprinkle provider conditionals through the codebase.

## Hybrid retrieval routing

`backend/retrieval/hybrid.py` routes between two strategies based on how many titles pass the hard filters:

| Candidate count | Strategy |
|----------------|----------|
| 0 or no semantic intent | Pure filter (SQL only, sorted by rating) |
| ≤ 200 | **Filter-first**: SQL → small candidate set → vector search restricted to that set |
| > 200 | **Search-first**: global vector search → fetch titles → post-hoc Python filter |

Thresholds: `FILTER_FIRST_MAX = 200`, `SEARCH_FIRST_MIN = 5000` (between = search-first).

## Ranking formula

```
final_score = vector_score  × 0.75
            + filter_bonus  × 0.15   # normalized rating (tmdb_rating / 10)
            + pop_prior     × 0.10   # log10(votes) / log10(max_votes)
```

- `vector_score`: `max(similarity × saliency)` across all matched ChromaDB elements for that title
- `filter_bonus`: intrinsic quality signal, not filter-match dependent
- `pop_prior`: log-dampened vote count, normalized within result set to avoid blockbuster dominance

---

## Dual-index pattern — do NOT bypass

Every title **must** be in BOTH indexes:
1. **SQLite** (`Title` table) — for structured filter queries.
2. **ChromaDB** — one document per semantic element (theme, character, setting, device, tone), tagged with `title_id`, `element_type`, `saliency`.

Never query one index and ignore the other. The retrieval layer (`backend/retrieval/`) is the only place that talks to both indexes simultaneously.

---

## Frontend ↔ Backend API convention

All backend routes are registered under the `/api` prefix (e.g. `/api/search`, `/api/genres`, `/api/titles/{id}`).

The Vite dev proxy forwards `/api/*` to `http://localhost:8000` **without** stripping the prefix — `changeOrigin: true` only, no `rewrite`. Do NOT add a `rewrite` rule to the proxy config; it would strip `/api` and cause 404s on the backend.

All fetch calls in `frontend/src/api/client.ts` use `const BASE = '/api'` — add new endpoints there, not in individual components.

---

## What NOT to do

- **Do not introduce code from a later phase into the import path of an earlier phase.** Each phase has a defined scope in TODO.md — respect it. If a future-phase module is drafted speculatively, keep it outside the production import graph (e.g. under `_phase3_draft/`) until its phase begins. The backend must start with only the dependencies the current phase requires.
- **Do not put real API keys in code.** All secrets come from `.env` via `backend/common/config.py`.
- **Do not commit the `data/` directory.** It's gitignored; it contains the live DB and vector store.
- **Do not add a new LLM provider** by patching call sites — add a new `LLMClient` subclass in `backend/common/llm_client.py`.
- **Do not duplicate title records** in SQLite — ingestion has a dedupe step keyed on TMDB ID.
- **Do not skip the enrichment step** before indexing — the ChromaDB documents are built from enrichment output, not raw TMDB data.
- **Do not use `os.getenv`** directly anywhere in the codebase.
- **Do not lazy-load relationships** in async SQLAlchemy — use `selectinload` in queries, or direct SQL on association tables.

---

## Current state

| Phase | Status |
|-------|--------|
| 0 — Setup & scaffolding | ✅ Complete |
| 1 — Ingestion & filter dashboard | ✅ Complete — filter-only, no LLM dependencies |
| 2 — Enrichment + vector index | ✅ Complete — recall@10 = 0.7857 (threshold 0.60). 55 titles indexed. Full catalog enrichment resumable via OpenRouter (default) or Groq (`--provider groq`). |
| 3 — Hybrid search + NL frontend | 🔜 Not started (draft code quarantined in `_phase3_draft/`) |
| 4 — Query orchestration | 🔜 Not started |
| 5 — Frontend polish | 🔜 Not started |

---

## Running the backend

```bash
uvicorn backend.api.main:app --reload
# Health check: GET http://localhost:8000/health
# Search: GET http://localhost:8000/api/search?genres=Action&rating_min=7
```

## Running the frontend dev server

```bash
cd frontend && pnpm dev
# Opens http://localhost:5173 (proxies /api → http://localhost:8000)
```

## Running ingestion (requires TMDB_API_KEY in .env)

```bash
python scripts/run_ingestion.py --movie-pages 2 --tv-pages 1 --skip-details  # quick dev test
python scripts/run_ingestion.py   # full run: ~1500 titles with details+credits
```
