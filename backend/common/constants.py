"""
constants.py — Controlled vocabularies shared across layers.

Contains:
    CONTROLLED_GENRES    list[str]  — canonical genre names (TMDB-derived)
    MEDIA_TYPES          list[str]  — ["movie", "tv"]
    ELEMENT_TYPES        list[str]  — ["theme", "character", "setting", "device", "tone"]
    SALIENCY_THRESHOLD   float      — minimum saliency to index an element (default 0.3)
"""
from __future__ import annotations


# Implemented in Phase 1.
