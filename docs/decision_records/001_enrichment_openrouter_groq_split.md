# ADR-001: Split LLM providers — OpenRouter for enrichment, Groq for intent extraction

**Date:** 2026-05-06  
**Status:** Accepted

## Context

Phase 2 used Groq `llama-3.3-70b-versatile` for enrichment (LLM semantic profile extraction).
The free tier limit is **100K tokens/day**, which translates to ~70-80 titles/day at ~1,300
tokens/title. With ~1,440 titles to enrich after the first run, full enrichment would take
18-20 days on the free tier.

Phase 3 (intent extraction) has a different performance profile: short prompts at query time,
where **latency matters** (a slow intent parse delays the whole search response). Groq is
purpose-built for low-latency inference and is the best fit for this use case.

## Decision

Split providers by use case:

| Use case | Provider | Reason |
|----------|----------|--------|
| Enrichment (batch, offline) | **OpenRouter** free tier | Higher throughput via model rotation across multiple free models; no per-day token cap |
| Phase 3 intent extraction (online, per-query) | **Groq** | Sub-100ms inference; lowest latency of any free provider; fits within 30 RPM easily for user-facing queries |

## OpenRouter free tier details

- API is OpenAI-compatible (`https://openrouter.ai/api/v1` + `openai` Python SDK)
- Free models rotate across: `meta-llama/llama-3.3-70b-instruct:free`, `nousresearch/hermes-3-llama-3.1-405b:free` (list maintained in `backend/enrichment/openrouter_client.py`)
- Per-model rate limit: 8 RPM
- Estimated daily capacity: ~200 req/model × 2 models = ~400 req/day
- At ~1,300 tokens/title: can enrich ~400 titles/day vs 80 with Groq alone
- Limitation: `:free` models route through upstream providers (Venice AI) that can experience congestion and return 429 "temporarily rate-limited upstream" unrelated to the account's per-model limit

## Consequences

- **Throughput improved:** ~5x more titles enrichable per day vs Groq alone
- **Reliability risk:** OpenRouter free-tier upstream congestion is out of our control; Groq remains available as `--provider groq` fallback
- **Eval unaffected:** recall@10 = 0.7857 unchanged (existing enrichment data not modified)
- **New dependency:** `openai>=1.30` (OpenAI-compatible client used for OpenRouter)
- **No Groq removed:** `llm_client.py` and `GroqEnrichmentClient` stay intact; `--provider groq` still works

## Alternatives considered

- **Multiple Groq accounts:** Against ToS
- **Groq paid tier:** Would solve the 100K TPD limit but costs money; user prefers free tier
- **Gemini free tier:** Was previously considered and removed from the project; Groq was chosen for all LLM work; OpenRouter now supplements for throughput
