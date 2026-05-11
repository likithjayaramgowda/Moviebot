"""
llm_client.py — Swappable LLM client abstraction.

Design contract:
    LLMClient (ABC)
        async def generate(prompt: str, *, json_mode: bool = False) -> str

    GroqLLMClient — wraps groq SDK, model llama-3.3-70b-versatile

    get_llm_client() — factory that reads config and returns the active client

To switch providers: add a new LLMClient subclass here and change get_llm_client().
Do not sprinkle provider conditionals through the codebase.

Note: enrichment-specific client (with SemanticProfile parsing, rate limiter, retry)
lives in backend/enrichment/llm_client.py. This module is for the general
generate() interface used by other layers (e.g. intent extraction in Phase 3).
"""
from __future__ import annotations

# Implemented in Phase 3 (intent extraction).
