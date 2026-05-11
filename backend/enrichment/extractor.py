from __future__ import annotations

import logging

from backend.common.themes import CINEMATIC_THEMES, THEME_SET
from backend.enrichment.cache import log_new_themes
from backend.enrichment.llm_client import EnrichmentClient
from backend.enrichment.models import SemanticProfile
from backend.ingestion.normalizer import MasterRecord

logger = logging.getLogger(__name__)

_THEME_VOCAB_TEXT = "\n".join(f"  - {t}" for t in CINEMATIC_THEMES)

_PROFILE_JSON_SCHEMA = """{
  "themes": [
    {"concept": "<evocative phrase>", "saliency": <0.25–1.0>}
  ],
  "characters": [
    {"role_descriptor": "<narrative role, NOT name>", "traits": ["<trait>", ...], "saliency": <0.25–1.0>}
  ],
  "settings": [
    {"description": "<specific time/place/atmosphere>", "saliency": <0.25–1.0>}
  ],
  "narrative_devices": ["<technique>", ...],
  "tone": ["<adjective>", ...]
}"""


def _build_prompt(record: MasterRecord) -> str:
    cast_names = ", ".join(e.name for e in record.cast[:5]) or "Unknown"
    genres = ", ".join(record.genres) or "Unknown"
    director = record.director or "Unknown"
    plot = record.plot_summary or "(no plot summary available)"

    return f"""You are a cinema scholar extracting structured semantic intelligence from film/series data.

## TITLE
{record.title} ({record.release_year or "year unknown"}) [{record.media_type}]

## METADATA
Genres: {genres}
Director/Creator: {director}
Principal cast: {cast_names}

## PLOT SUMMARY
{plot}

## TASK
Extract a semantic profile as JSON. Follow these rules precisely.

### SALIENCY SCALE
- 1.0  → This concept IS the film. Remove it and the story collapses.
- 0.8  → Very prominent. Central to multiple major scenes.
- 0.6  → Clearly present. A significant subplot or recurring motif.
- 0.4  → Present but secondary. Colours atmosphere or a minor arc.
- 0.25 → MINIMUM THRESHOLD — do not include anything below this.

### THEMES (3–8 required)
Use SPECIFIC, EVOCATIVE phrases — never single words.
  BAD:  "friendship"
  GOOD: "friendship forged under brutal oppression"

Prefer themes from this vocabulary (you MAY invent new ones when necessary):
{_THEME_VOCAB_TEXT}

### CHARACTERS (2–5 required)
Describe NARRATIVE ROLES, not character names.
  BAD:  "Walter White"
  GOOD: "brilliant but embittered man who embraces evil to reclaim agency"
Include 2–4 specific behavioral traits per character.

### SETTINGS (1–3 required)
Describe place + time + atmosphere in one specific phrase.
  BAD:  "USA"
  GOOD: "sun-scorched California high desert as moral wasteland"

### NARRATIVE_DEVICES
List structural/storytelling techniques as plain strings.
Examples: "non-linear timeline", "unreliable narrator", "frame narrative", "multiple POV", "slow burn"

### TONE
List 2–5 mood/emotional-register adjectives.
Examples: "bleak", "darkly comic", "tense", "melancholic", "triumphant", "unsettling"

## OUTPUT FORMAT
Return ONLY valid JSON — no prose, no markdown, no explanation:
{_PROFILE_JSON_SCHEMA}
"""


def _check_for_hallucinations(record: MasterRecord, profile: SemanticProfile) -> list[str]:
    """
    Flag theme concepts whose keywords don't appear in source text at all.
    This is a loose signal check, not a filter — flagged themes are logged, not removed.
    """
    source = " ".join([
        record.title,
        record.plot_summary or "",
        " ".join(record.genres),
        record.director or "",
        " ".join(e.name for e in record.cast[:5]),
    ]).lower()

    suspicious = []
    for theme in profile.themes:
        words = [w for w in theme.concept.lower().split() if len(w) > 4]
        if words and not any(w in source for w in words):
            suspicious.append(theme.concept)
    return suspicious


def _find_new_themes(profile: SemanticProfile) -> list[str]:
    """Return theme concepts not in the seed vocabulary."""
    return [t.concept for t in profile.themes if t.concept not in THEME_SET]


async def extract_profile(record: MasterRecord, client: EnrichmentClient) -> SemanticProfile:
    """
    Call the LLM to extract a SemanticProfile from a MasterRecord.
    Logs hallucination suspects and new vocabulary inventions.
    """
    if not record.plot_summary:
        logger.warning(
            "tmdb_id=%s (%s) has no plot summary — profile quality will be low",
            record.tmdb_id,
            record.title,
        )

    prompt = _build_prompt(record)
    profile = await client.extract_profile(prompt)

    # Hallucination check
    suspects = _check_for_hallucinations(record, profile)
    if suspects:
        logger.info(
            "tmdb_id=%s — possible hallucinations flagged: %s",
            record.tmdb_id,
            suspects,
        )

    # New theme vocabulary
    new_themes = _find_new_themes(profile)
    if new_themes:
        logger.debug("tmdb_id=%s invented new themes: %s", record.tmdb_id, new_themes)
        log_new_themes(record.tmdb_id, record.title, new_themes)

    return profile
