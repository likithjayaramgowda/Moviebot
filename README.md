# Moviebot — AI-Powered Movie & Series Discovery

A hybrid recommendation dashboard that combines structured metadata filters (genre, year, rating, cast) with concept-level semantic plot search. Ask "something like Arrival but more grounded and hopeful" and get ranked results with "why this match?" explanations.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│  Layer 1 · INGESTION        TMDB API → raw titles           │
│           Normalize, dedupe, produce clean master records    │
├─────────────────────────────────────────────────────────────┤
│  Layer 2 · ENRICHMENT       Groq llama-3.3-70b-versatile     │
│           Extract per-title semantic profile:                │
│           themes (+ saliency 0–1), character archetypes,    │
│           setting/atmosphere, narrative devices, tone        │
├─────────────────────────────────────────────────────────────┤
│  Layer 3 · DUAL INDEXING                                     │
│           SQLite  — filterable metadata (genre, year, …)    │
│           ChromaDB — embeddings of each semantic element     │
│                       (many vectors per title)               │
├─────────────────────────────────────────────────────────────┤
│  Layer 4 · QUERY ORCHESTRATION                               │
│           Intent extractor → hard filters + soft intent     │
│           Hybrid retrieval (filter-first vs search-first)   │
│           Ranking: vector sim × saliency × filter strength  │
├─────────────────────────────────────────────────────────────┤
│  Layer 5 · PRESENTATION     React + Vite + Tailwind         │
│           Query chips, result cards, "why this match?",     │
│           inline faceted refinement                          │
└─────────────────────────────────────────────────────────────┘
```

**Embeddings:** `all-MiniLM-L6-v2` via sentence-transformers (local, free)  
**LLM:** Groq `llama-3.3-70b-versatile` (free tier) — sole LLM, no fallback  
**No paid infrastructure** — everything runs locally.

---

## Prerequisites

| Tool | Version | Where to get |
|------|---------|--------------|
| Python | 3.11+ | https://python.org |
| Node.js | 20+ | https://nodejs.org |
| pnpm | 8+ | `npm i -g pnpm` |
| TMDB API key | — | https://www.themoviedb.org/settings/api |
| Groq API key | — | https://console.groq.com/keys |

---

## Setup

See **INSTRUCTION.md** for the complete step-by-step guide with exact commands.

### Quick reference

```bash
# 1. Create and activate Python venv
python -m venv venv
# Windows:  venv\Scripts\activate
# Unix:     source venv/bin/activate

# 2. Install Python dependencies
pip install -e ".[dev]"

# 3. Copy env and fill in keys
cp .env.example .env

# 4. Install frontend dependencies
cd frontend && pnpm install && cd ..

# 5. Start backend
uvicorn backend.api.main:app --reload

# 6. Start frontend (separate terminal)
cd frontend && pnpm dev
```

---

## Running the pipeline (after Phase 1+)

```bash
python scripts/run_ingestion.py        # Pull TMDB → SQLite
python scripts/run_enrichment.py       # LLM enrich → semantic profiles
python scripts/run_indexing.py         # Build ChromaDB vector index
```

---

## Project layout

```
backend/
  ingestion/    Layer 1 — TMDB fetch, normalize, dedupe
  enrichment/   Layer 2 — LLM semantic profile extraction
  indexing/     Layer 3 — SQLite + ChromaDB writers
  retrieval/    Layer 4 — hybrid retrieval engine
  query/        Layer 4 — intent extraction, query planning
  api/          Layer 5 — FastAPI routes
  common/       Shared config, DB sessions, LLM client factory

frontend/       React + Vite + TS + Tailwind UI
scripts/        One-off CLI pipeline scripts
data/           Runtime data (gitignored) — db, chroma, cache
docs/           Architecture notes, decision records
```
