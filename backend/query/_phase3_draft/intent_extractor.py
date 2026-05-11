# DRAFT — not used until Phase 3. Do not import from production code.
from __future__ import annotations

import json
import logging
import re

from groq import AsyncGroq

from backend.common.vocabularies import ALL_GENRE_NAMES
from backend.query.models import HardFilters, IntentSchema, UncertaintyFlag

logger = logging.getLogger(__name__)

_GENRE_LIST = "\n".join(f"  - {g}" for g in sorted(ALL_GENRE_NAMES))

_SYSTEM_PROMPT = f"""You are a movie/TV search query parser. Parse the user's natural-language query and return ONLY a JSON object with this exact structure:

{{
  "hard_filters": {{
    "genres": [],           // List of genre names from the controlled vocabulary ONLY
    "year_min": null,       // Integer year or null
    "year_max": null,       // Integer year or null
    "rating_min": null,     // Float 0-10 or null
    "content_type": null,   // "movie" or "tv" or null
    "cast_includes": [],    // Actor/character names as mentioned, exact strings
    "director_includes": [],// Director names as mentioned
    "language": null        // ISO 639-1 code ("en", "fr", "ko", "ja", etc.) or null
  }},
  "semantic_intent": "",    // The conceptual/thematic/plot description for semantic search. All vibes, moods, themes, and plot elements NOT captured by hard_filters.
  "uncertainty_flags": []   // [{{"field": "...", "interpretation": "...", "alternatives": [...]}}] — only for genuinely ambiguous cases
}}

CONTROLLED GENRE VOCABULARY (use ONLY these exact names, case-sensitive):
{_GENRE_LIST}

EXTRACTION RULES:
- Only populate hard_filter fields when CONFIDENT. Leave null/empty when uncertain.
- "high-rated", "acclaimed", "well-reviewed" → rating_min: 7.0
- "masterpiece", "greatest" → rating_min: 8.0
- User gives explicit rating number → use it exactly
- "90s films" → year_min: 1990, year_max: 1999; "recent" → year_min: 2015
- Normalize genre variants: "sci-fi"→"Science Fiction", "rom-com"→"Romance,Comedy", "western"→"Western"
- "psychological" is NOT a genre — put it in semantic_intent
- content_type: "movie" for film/movie, "tv" for show/series/season
- Cast/director: extract only if explicitly named ("starring Tom Cruise" → cast_includes: ["Tom Cruise"])
- semantic_intent: the residual conceptual description that vector search will use. Be specific and evocative.
  - "desert" → "harsh desert landscape setting"
  - "redemption" → "personal redemption and moral transformation"
  - Include all thematic, atmospheric, and plot concepts NOT in hard_filters

EXAMPLES:
User: "high-rated action movie starring Tom Cruise set in a desert"
Output: {{"hard_filters": {{"genres": ["Action"], "rating_min": 7.0, "content_type": "movie", "cast_includes": ["Tom Cruise"]}}, "semantic_intent": "harsh desert setting action adventure", "uncertainty_flags": []}}

User: "wrongful imprisonment and redemption through unlikely friendship"
Output: {{"hard_filters": {{}}, "semantic_intent": "wrongful imprisonment redemption through unlikely friendship behind bars", "uncertainty_flags": []}}

User: "Korean thriller about family secrets"
Output: {{"hard_filters": {{"genres": ["Thriller"], "language": "ko"}}, "semantic_intent": "family secrets dark hidden past revelations", "uncertainty_flags": []}}"""


def _extract_json_obj(text: str) -> str:
    text = re.sub(r"```(?:json)?\s*", "", text).strip().rstrip("`").strip()
    start = text.find("{")
    if start == -1:
        raise ValueError("No JSON object found")
    depth = 0
    for i, ch in enumerate(text[start:], start):
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[start : i + 1]
    raise ValueError("Unterminated JSON object")


def _normalize_genres(raw: list[str]) -> list[str]:
    vocab = {g.lower(): g for g in ALL_GENRE_NAMES}
    result = []
    for g in raw:
        canonical = vocab.get(g.strip().lower())
        if canonical:
            result.append(canonical)
        else:
            logger.debug("Intent extractor returned unknown genre %r — dropping", g)
    return result


async def extract_intent(query: str, api_key: str) -> IntentSchema:
    """Parse a natural-language query into a structured IntentSchema using Groq."""
    client = AsyncGroq(api_key=api_key)
    try:
        response = await client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": query},
            ],
            response_format={"type": "json_object"},
            temperature=0.1,
        )
        raw = response.choices[0].message.content
    except Exception as exc:
        logger.error("Groq intent extraction failed: %s", exc)
        return IntentSchema(semantic_intent=query)

    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        try:
            data = json.loads(_extract_json_obj(raw))
        except Exception:
            logger.error("Could not parse intent JSON: %.400s", raw)
            return IntentSchema(semantic_intent=query)

    try:
        hf_raw = data.get("hard_filters", {}) or {}
        hf = HardFilters(
            genres=_normalize_genres(hf_raw.get("genres") or []),
            year_min=hf_raw.get("year_min"),
            year_max=hf_raw.get("year_max"),
            rating_min=hf_raw.get("rating_min"),
            content_type=hf_raw.get("content_type"),
            cast_includes=hf_raw.get("cast_includes") or [],
            director_includes=hf_raw.get("director_includes") or [],
            language=hf_raw.get("language"),
        )
        flags = [
            UncertaintyFlag(**f) for f in (data.get("uncertainty_flags") or [])
            if isinstance(f, dict) and "field" in f
        ]
        return IntentSchema(
            hard_filters=hf,
            semantic_intent=str(data.get("semantic_intent") or ""),
            uncertainty_flags=flags,
        )
    except Exception as exc:
        logger.error("Failed to build IntentSchema: %s", exc)
        return IntentSchema(semantic_intent=query)
