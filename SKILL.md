# SKILL.md — Project-specific procedures

Concrete commands for common operations. Run all commands from the project root.

---

## Run the full ingestion pipeline

```bash
# Full run: top 1000 movies (50 pages) + top 500 TV (25 pages), with details+credits
python scripts/run_ingestion.py

# Quick dev run: 2 pages each (~40 titles), skip details/credits for speed
python scripts/run_ingestion.py --movie-pages 2 --tv-pages 1 --skip-details

# Custom run
python scripts/run_ingestion.py --movie-pages 10 --tv-pages 5 --concurrency 15

# Options:
#   --movie-pages N     Pages of top-rated movies (20/page). Default: 50
#   --tv-pages N        Pages of top-rated TV (20/page). Default: 25
#   --concurrency N     Parallel TMDB detail+credits requests. Default: 10
#   --skip-details      Use only discover data; skip detail/credits fetch
#   --log-level         DEBUG | INFO | WARNING | ERROR
```

---

## Inspect the SQLite database

```bash
# Count titles by type
python -c "
import asyncio
from sqlalchemy import select, func
from backend.common.db import get_session
from backend.ingestion.models import Title

async def main():
    async with get_session() as s:
        movies = await s.scalar(select(func.count()).where(Title.media_type == 'movie'))
        tv = await s.scalar(select(func.count()).where(Title.media_type == 'tv'))
        print(f'Movies: {movies}, TV: {tv}')
asyncio.run(main())
"

# List top 5 by rating
python -c "
import asyncio
from sqlalchemy import select
from backend.common.db import get_session
from backend.ingestion.models import Title

async def main():
    async with get_session() as s:
        rows = await s.execute(
            select(Title.title, Title.year, Title.tmdb_rating)
            .order_by(Title.tmdb_rating.desc()).limit(5)
        )
        for r in rows:
            print(r.title, r.year, r.tmdb_rating)
asyncio.run(main())
"
```

---

## Re-run enrichment for a single title (Phase 2+)

```bash
python scripts/run_enrichment.py --title-id 550
# Force re-enrichment even if profile exists:
python scripts/run_enrichment.py --title-id 550 --force
```

---

## Inspect a title's semantic profile (Phase 2+)

```bash
python -c "
import asyncio, json
from sqlalchemy import select
from backend.common.db import get_session
from backend.ingestion.models import Title

async def main():
    async with get_session() as s:
        t = await s.scalar(select(Title).where(Title.tmdb_id == 550))
        print(json.dumps(t.semantic_profile, indent=2))
asyncio.run(main())
"
# Or via API:
# GET http://localhost:8000/api/titles/550/profile
```

---

## Add a new genre to the controlled vocabulary

1. Open `backend/common/vocabularies.py`.
2. Add `{tmdb_id: "Genre Name"}` to `MOVIE_GENRES` or `TV_GENRES`.
3. Re-run ingestion to populate the new genre in SQLite.

---

## Linting and formatting

```bash
ruff check .          # lint
ruff format .         # auto-format
ruff check . --fix    # lint + auto-fix safe rules
```

---

## Start the full stack locally

Terminal 1 (backend):
```powershell
.\venv\Scripts\Activate.ps1   # activate venv
uvicorn backend.api.main:app --reload
# http://localhost:8000/health
# http://localhost:8000/api/search
```

Terminal 2 (frontend):
```powershell
cd frontend
pnpm dev
# http://localhost:5173
```

---

## Check ChromaDB collection stats (Phase 2+)

```bash
python -c "
import chromadb
from backend.common.config import get_settings
s = get_settings()
client = chromadb.PersistentClient(path=s.chroma_persist_dir)
col = client.get_collection('semantic_elements')
print('Count:', col.count())
"
```

---

## Run the enrichment pipeline (Phase 2+)

```bash
# Default: OpenRouter free tier with model rotation
python scripts/run_enrichment.py --limit 50

# Resume from last unenriched title (default) — safe to re-run after interruption
python scripts/run_enrichment.py --resume

# Check today's per-model OpenRouter usage (daily cap: 200 req/model)
python scripts/run_enrichment.py --usage

# Switch to Groq if OpenRouter upstream is congested (100K TPD free tier)
python scripts/run_enrichment.py --provider groq

# Force re-enrichment even if profile exists
python scripts/run_enrichment.py --limit 10 --force

# Enrich a single title
python scripts/run_enrichment.py --title-id 278

# OpenRouter free tier notes:
#   Models: llama-3.3-70b-instruct:free + hermes-3-llama-3.1-405b:free
#   Rate limit: 8 RPM per model; daily cap ~200 req/model
#   Pacing: 8s between requests per model
#   If you see persistent 429 ("temporarily rate-limited upstream"), the Venice
#   upstream provider is congested — try again at off-peak hours or use --provider groq.

# Options: --provider openrouter|groq, --limit N, --rpm N, --usage,
#           --resume/--no-resume, --force, --title-id ID, --log-level
```

## Inspect OpenRouter daily usage

```bash
python scripts/run_enrichment.py --usage
# Shows per-model used/remaining for UTC today with a visual bar
```

---

## Build the vector index (Phase 2+)

```bash
# Index all enriched-but-not-yet-indexed titles
python scripts/run_indexing.py

# Wipe and rebuild from scratch
python scripts/run_indexing.py --rebuild

# Index only first N titles (dev/debug)
python scripts/run_indexing.py --limit 50
```

---

## Run the recall@10 eval (Phase 2 — direct ChromaDB)

```bash
# Evaluate vector search against 15 hand-crafted queries in eval/queries.json
python scripts/run_eval.py

# Verbose: show per-query recall and top-10 results
python scripts/run_eval.py --verbose

# Options: --queries PATH, --top-k N, --verbose, --log-level
# Exit code 0 if avg recall@10 >= 0.60, 1 otherwise
```

## Run the end-to-end hybrid eval (Phase 3 — requires backend running)

```bash
# Start backend first:
uvicorn backend.api.main:app --reload

# Then in another terminal:
python scripts/run_hybrid_eval.py --verbose

# Options: --api-url URL, --top-k N, --verbose
# Exit code 0 if >= 12/15 eval queries hit expected title in top-5
```

## Test the NL search via API

```bash
# Parse intent only (no search)
curl "http://localhost:8000/api/intent?q=high+rated+action+movie+starring+Tom+Cruise"

# Hybrid search
curl "http://localhost:8000/api/search?q=wrongful+imprisonment+and+redemption"

# Hybrid search with sidebar filter overlay
curl "http://localhost:8000/api/search?q=space+exploration+isolation&rating_min=7"
```

---

## Run tests

```bash
pytest                              # all 56 tests
pytest tests/test_normalizer.py     # normalizer only
pytest tests/test_search_api.py     # API only
pytest tests/test_phase2.py         # Phase 2: SemanticProfile + VectorIndex + recall@10
pytest -v                           # verbose with test names
```
