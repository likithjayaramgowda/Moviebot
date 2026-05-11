# TODO — Moviebot Phases

## Recently completed

| Date | Item |
|------|------|
| 2026-05-06 | Switched enrichment to OpenRouter free tier with model rotation (Llama 3.3 70B, Hermes 3 405B). Groq retained for Phase 3 intent extraction and as --provider groq fallback. openai package added; openrouter_client.py created with per-model rate limiter and daily usage tracker. Eval still passes recall@10=0.7857. |
| 2026-05-05 | Phase 2 complete — enrichment (Groq/llama-3.3-70b), vector index (ChromaDB/all-MiniLM-L6-v2), eval passes recall@10=0.7857 (threshold 0.60) on 14/15 eval queries. 55 titles indexed; full catalog enrichment is resumable (Groq free tier 100K TPD). |
| 2026-05-05 | Removed Gemini; committed to Groq as sole LLM. Updated README, INSTRUCTION, SKILL, CLAUDE docs. Installed groq package. |
| 2026-05-05 | Scope fix — Phase 3/4 code (intent_extractor, hybrid search, NL search bar) was prematurely introduced into the Phase 1 import path. Removed from production graph; intent_extractor.py quarantined to backend/query/_phase3_draft/. Backend now starts cleanly with no LLM dependencies. |
| 2026-05-04 | Phase 1 complete — ingestion pipeline, SQLite schema, /api/search + /api/genres + /api/titles/{id}, filter-only React frontend, 23 passing tests |
| 2026-05-04 | Phase 0 complete — directory scaffold, all docs, pyproject.toml, .env.example, .gitignore, backend skeleton |

---

## Phase 0 — Setup & Scaffolding ✅

- [x] Create directory structure (backend/, frontend/, data/, scripts/, docs/)
- [x] README.md, CLAUDE.md, TODO.md, SKILL.md, INSTRUCTION.md
- [x] pyproject.toml with all dependencies
- [x] .env.example, .gitignore
- [x] Backend: empty Python modules with docstrings for all layers
- [x] Backend: `backend/api/main.py` with GET /health → {"status": "ok"}
- [x] Frontend: Vite + React + TS + Tailwind scaffold

---

## Phase 1 — Ingestion & Filter Dashboard ✅

- [x] `backend/common/config.py` — pydantic-settings Settings, get_settings()
- [x] `backend/common/db.py` — async SQLAlchemy engine + session factory + create_all()
- [x] `backend/common/vocabularies.py` — TMDB canonical genre maps (movies + TV)
- [x] `backend/ingestion/models.py` — Title, Genre, CastMember ORM models + indexes
- [x] `backend/ingestion/tmdb_client.py` — async TMDB client (top_rated movie/tv, details, credits) with tenacity retry
- [x] `backend/ingestion/normalizer.py` — MasterRecord + normalize_movie/normalize_tv
- [x] `backend/ingestion/pipeline.py` — concurrent fetch → normalize → upsert pipeline
- [x] `backend/indexing/structured.py` — upsert_title (SQL-native genre/cast sync, no lazy loads)
- [x] `backend/api/routers/search.py` — GET /api/search (genres[], year, rating, type, cast, director, pagination, sort) + GET /api/genres
- [x] `backend/api/routers/titles.py` — GET /api/titles/{id}, GET /api/titles/{id}/profile
- [x] `backend/api/main.py` — lifespan startup (mkdir + create_all), CORS, router registration
- [x] `scripts/run_ingestion.py` — full CLI with argparse (--movie-pages, --tv-pages, --skip-details)
- [x] Frontend: FilterSidebar (genres, year, rating, type, cast, director, sort)
- [x] Frontend: ResultCard (poster, title, year, rating, genres, plot preview)
- [x] Frontend: Pagination component
- [x] Frontend: App.tsx wired with debounce, abort controller, loading/empty states
- [x] `tests/test_normalizer.py` — 9 tests passing
- [x] `tests/test_search_api.py` — 14 tests passing (total 23/23 green)
- [x] Updated pyproject.toml: added aiosqlite, tenacity; fixed build-backend

---

## Phase 2 — Enrichment + Dual Indexing ✅

- [x] `backend/common/themes.py` — 80-item seed vocabulary; LLM nudged toward these, new ones logged
- [x] `backend/enrichment/models.py` — `SemanticProfile`, `ThemeEntry`, `CharacterEntry`, `SettingEntry`
- [x] `backend/enrichment/llm_client.py` — `GroqEnrichmentClient` (JSON mode, retry, RPM rate limiter)
- [x] `backend/enrichment/extractor.py` — prompt builder + hallucination checker + new-theme logger
- [x] `backend/enrichment/cache.py` — cache by (tmdb_id, content_hash); re-runs are free
- [x] `backend/enrichment/pipeline.py` — resumable batch enrichment with --limit/--resume/--force
- [x] `backend/indexing/vector.py` — `VectorIndex` (ChromaDB + all-MiniLM-L6-v2); per-element vectors
- [x] `scripts/run_enrichment.py` — CLI with --limit, --resume, --force, --rpm, --title-id
- [x] `scripts/run_indexing.py` — CLI with --rebuild, --limit
- [x] `scripts/run_eval.py` — recall@10 eval against hand-crafted query set
- [x] `eval/queries.json` — 15 hand-crafted queries with expected TMDB IDs
- [x] `docs/semantic_profile_spec.md` — authoritative schema contract
- [x] Eval result: recall@10 = **0.7857** on 14/15 queries (1 skipped, titles not in catalog)
- [x] Groq free tier note: 100K tokens/day limit; run_enrichment.py is resumable across days

---

## Phase 4 — Query Orchestration (Hybrid Search)

- [ ] `backend/query/models.py` — QueryPlan, HardFilter, SoftIntent, HybridResult, MatchedElement
- [ ] `backend/query/intent_extractor.py` — LLM call: NL query → QueryPlan
- [ ] `backend/retrieval/filter_retriever.py` — build SQLAlchemy query from HardFilter list
- [ ] `backend/retrieval/vector_retriever.py` — ChromaDB ANN search per soft intent, group by title_id
- [ ] `backend/retrieval/ranker.py` — fuse vector_score × saliency + filter_match → ranked HybridResult list
- [ ] `backend/retrieval/hybrid.py` — selectivity-based routing (filter-first vs search-first)
- [ ] Update `/api/search` to accept optional `q` (NL query) and route through hybrid engine
- [ ] `scripts/run_eval.py` — eval set with precision@5, recall@5, MRR
- [ ] Test: end-to-end hybrid query returns ranked results

---

## Phase 5 — Frontend Polish

- [ ] Natural-language search bar wired to POST /api/search with `q` param
- [ ] QueryChip components — editable extracted filter chips from QueryPlan
- [ ] WhyMatch component — expandable "why this match?" panel (shows matched_elements)
- [ ] FacetPanel — inline facet refinement without full page reload
- [ ] Loading skeleton for individual cards
- [ ] Error boundary
- [ ] Responsive polish
