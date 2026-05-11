"""
response_parser.py — Parse and validate raw LLM JSON output into SemanticProfile.

Handles:
    - JSON wrapped in markdown code fences (```json ... ```)
    - Missing optional fields (fills defaults)
    - Saliency values out of [0, 1] range (clamps)
    - Completely invalid JSON (raises EnrichmentParseError)

Raises:
    EnrichmentParseError — when the LLM response cannot be parsed into a valid profile.
"""
from __future__ import annotations


# Implemented in Phase 2.
