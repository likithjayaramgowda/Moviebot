"""
prompt_builder.py — Constructs the LLM extraction prompt for a given title.

Input:  TitleRecord (title, year, genre names, overview, top cast)
Output: str — a structured prompt that instructs the LLM to return JSON
        matching the SemanticProfile schema.

The prompt instructs the model to:
    1. Identify 3–8 central themes with saliency scores.
    2. Describe 2–5 principal character archetypes.
    3. Identify 1–3 settings/atmospheres.
    4. Note notable narrative devices.
    5. Describe overall tone in 2–5 adjectives.
    6. Return ONLY a JSON object — no prose.
"""
from __future__ import annotations


# Implemented in Phase 2.
