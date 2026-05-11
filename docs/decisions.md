# Architecture Decision Records

## ADR-001 — Gemini 2.0 Flash as primary LLM (with Groq fallback)

**Status:** Accepted  
**Date:** 2026-05-04

**Context:** The enrichment layer needs an LLM capable of structured JSON extraction from movie metadata. Options: OpenAI GPT-4o (paid), Claude Haiku (paid), Gemini 2.0 Flash (free tier via AI Studio), Groq (free tier, various open models).

**Decision:** Use Gemini 2.0 Flash as primary. Add an abstract `LLMClient` interface so Groq can be swapped in by changing one factory function — no call-site changes.

**Consequences:** Free tier rate limits apply (~15 RPM on Gemini free). Enrichment pipeline must include rate-limiting and exponential backoff. Batch sizes should default to conservative values (10–20 titles/run) to stay within limits.

---

## ADR-002 — Per-element vectors instead of single plot embedding

**Status:** Accepted  
**Date:** 2026-05-04

**Context:** Should each title get one vector (from its full plot/overview) or multiple vectors (one per semantic element)?

**Decision:** Multiple vectors per title. The LLM extracts 3–8 themes, 2–5 character profiles, 1–3 settings, etc. Each gets its own embedding in ChromaDB, tagged with saliency.

**Consequences:** ChromaDB document count = ~15–20× title count. For 10,000 titles this is ~150k–200k vectors — well within ChromaDB's local capacity. Ranker complexity increases slightly (must group results by title_id and aggregate scores) but match quality improves substantially.

---

## ADR-003 — SQLite over PostgreSQL

**Status:** Accepted  
**Date:** 2026-05-04

**Context:** Structured metadata needs a relational store. PostgreSQL offers full-text search and better concurrency; SQLite is simpler, zero-infrastructure, ships as a file.

**Decision:** SQLite with SQLAlchemy async (aiosqlite). For a personal local-only tool with a dataset of <50k titles and a single user, SQLite is entirely sufficient.

**Consequences:** No connection pooling concerns. DATABASE_URL stays `sqlite+aiosqlite:///./data/moviebot.db`. If the project ever moves to a server deployment, switching to PostgreSQL requires only changing the URL and installing asyncpg.

---

## ADR-004 — sentence-transformers (all-MiniLM-L6-v2) for embeddings

**Status:** Accepted  
**Date:** 2026-05-04

**Context:** Embedding model options: OpenAI text-embedding-3-small (paid, high quality), Cohere Embed (paid), all-MiniLM-L6-v2 (free, local, 384-dim), BGE-small (free, local, 384-dim).

**Decision:** all-MiniLM-L6-v2. Runs locally on CPU, ~80MB download, good enough quality for semantic similarity on short descriptive phrases (the use case here). No API calls, no costs, no rate limits.

**Consequences:** First run downloads the model weights (~80MB). Inference on CPU: ~5–15ms per sentence. For batch indexing 10k titles × 15 elements = 150k embeddings ≈ 15–40 minutes on CPU (one-time cost).

---

## ADR-005a — google-genai SDK (not google-generativeai)

**Status:** Accepted  
**Date:** 2026-05-04

**Context:** Two Python SDKs exist for Gemini: the old `google-generativeai` (deprecated) and the new `google-genai>=1.0`. The new SDK is required for structured output (`response_schema=`) and the async client (`client.aio.models.generate_content`).

**Decision:** Use `google-genai>=1.0`. Import as `from google import genai; from google.genai import types as genai_types`. Client instantiation: `genai.Client(api_key=...)`. Config: `genai_types.GenerateContentConfig(response_mime_type="application/json", response_schema=SemanticProfile, temperature=0.2)`.

**Consequences:** `google-generativeai` must NOT be installed — the two packages conflict. The tenacity retry predicate checks for "429", "500–504" in the error message string (not exception type) because the SDK wraps errors inconsistently.

---

## ADR-005b — Retry only transient errors (not 4xx auth failures)

**Status:** Accepted  
**Date:** 2026-05-04

**Context:** The initial retry policy used `retry_if_exception_type(Exception)`, which retried all errors including `400 INVALID_ARGUMENT` (bad API key). This caused 3 retries × ~6s each = 18+ seconds wasted per title when the key is invalid.

**Decision:** Use `retry_if_exception(_is_transient)` where `_is_transient` checks `str(exc)` for "429", "500", "502", "503", "504". Auth errors (400, 403) fail immediately.

**Consequences:** Invalid API key fails fast within 1 second. Rate-limit and server errors still get up to 4 attempts with exponential backoff (5s → 10s → 20s → 40s, capped at 60s).

---

## ADR-005 — ChromaDB in persistent local mode

**Status:** Accepted  
**Date:** 2026-05-04

**Context:** Vector database options: Pinecone (paid), Weaviate (self-hosted or cloud), Qdrant (local), ChromaDB (local).

**Decision:** ChromaDB with `PersistentClient` writing to `data/chroma/`. Zero infrastructure, Python-native, supports metadata filtering, actively maintained.

**Consequences:** No server process to manage. Data lives in `data/chroma/` (gitignored). Rebuilding from scratch is `--rebuild` flag on `scripts/run_indexing.py`.
