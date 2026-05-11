# INSTRUCTION.md — Manual setup steps (human required)

Complete these steps **in order** before running any code. Steps marked 🔑 require creating an account or generating a key in a web browser.

---

## Step 1 🔑 — Get a TMDB API key (free)

1. Go to https://www.themoviedb.org/signup and create a free account.
2. After verifying your email, go to https://www.themoviedb.org/settings/api
3. Click **"Create"** → choose **"Developer"** → accept the terms.
4. Fill in the application form (any reasonable values; this is a personal project).
5. Copy the **API Read Access Token (v4 auth)** — it starts with `eyJ…`
   - Alternatively use the shorter **API Key (v3 auth)** — the client supports both.
6. Keep this value; you'll paste it into `.env` in Step 4.

---

## Step 2a 🔑 — Get an OpenRouter API key (free, no credit card)

Used for enrichment (default provider — model rotation across free-tier models).

1. Go to https://openrouter.ai/keys
2. Sign in or create a free account (no credit card required).
3. Click **"Create Key"**, give it a name, and copy the key (starts with `sk-or-…`).
4. Keep this value; you'll paste it into `.env` in Step 4.

---

## Step 2b 🔑 — Get a Groq API key (free)

Used as fallback enrichment provider and for Phase 3 intent extraction.

1. Go to https://console.groq.com/keys
2. Sign in or create a free Groq account.
3. Click **"Create API key"**, give it a name, and copy the key (starts with `gsk_…`).
4. Keep this value; you'll paste it into `.env` in Step 4.

---

## Step 3 — Install system tools

### Python 3.11+ (3.12 or 3.14 also fine)

- Windows: https://www.python.org/downloads/ — download the latest 3.11+ installer.
  - During install, check **"Add Python to PATH"**.
- Verify: `python --version`

### Node.js 20+

- Windows: https://nodejs.org/en/download — download the LTS installer.
- Verify: `node --version`

### pnpm

```powershell
npm install -g pnpm
pnpm --version
```

---

## Step 4 — Set up .env

```powershell
# From C:\Users\User\Desktop\Moviebot
Copy-Item .env.example .env
```

Open `.env` in any text editor and fill in:

```
TMDB_API_KEY=<paste your TMDB key here>
GROQ_API_KEY=<paste your Groq key here>
OPENROUTER_API_KEY=<paste your OpenRouter key here>
```

Leave `DATABASE_URL` and `CHROMA_PERSIST_DIR` as-is.

---

## Step 5 — Create Python virtual environment and install dependencies

```powershell
python -m venv venv

# Activate (Windows PowerShell):
.\venv\Scripts\Activate.ps1

# If you get an execution policy error:
# Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser

# Install all dependencies:
pip install -e ".[dev]"
```

Verify:
```powershell
python -c "import fastapi, sqlalchemy, aiosqlite, tenacity; print('OK')"
```

---

## Step 6 — Install frontend dependencies

```powershell
cd frontend
npm install
cd ..
```

---

## Step 7 — Smoke test the backend

```powershell
uvicorn backend.api.main:app --reload
```

In another terminal or browser:
- `http://localhost:8000/health` → `{"status":"ok"}`
- `http://localhost:8000/api/search` → `{"total":0,"page":1,...,"results":[]}`
  (empty until you run ingestion)

Press `Ctrl+C` to stop.

---

## Step 8 — Smoke test the frontend

```powershell
cd frontend && npm run dev
```

Open `http://localhost:5173` — you should see the filter sidebar and empty results grid.

Press `Ctrl+C` to stop.

---

## Step 9 — Run the ingestion pipeline

With the backend NOT running (ingestion is a standalone script):

```powershell
# Quick test: ~40 titles, no detail fetch (~30 seconds)
python scripts/run_ingestion.py --movie-pages 2 --tv-pages 1 --skip-details

# Full run: ~1500 titles with cast + credits (~5–15 minutes depending on connection)
python scripts/run_ingestion.py
```

After ingestion, restart the backend and refresh the frontend — you should see title cards.

---

## You're ready for Phase 3

Phase 2 is complete. The enrichment pipeline (`scripts/run_enrichment.py`) defaults to
OpenRouter free-tier models with rotation. Groq is available as `--provider groq` (100K TPD).

Run enrichment + indexing after ingestion:
```powershell
# Enrich titles via OpenRouter (default — model rotation, resumable)
python scripts/run_enrichment.py

# Check today's per-model OpenRouter usage
python scripts/run_enrichment.py --usage

# Use Groq instead (if OpenRouter upstream is congested)
python scripts/run_enrichment.py --provider groq

# Index newly enriched titles into ChromaDB
python scripts/run_indexing.py

# Verify vector search quality (should report recall@10 >= 0.60)
python scripts/run_eval.py --verbose
```

When ready, tell Claude Code to implement **Phase 3 — Hybrid NL Search**.
