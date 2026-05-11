# Semantic Profile Specification

Version: 1.0 (Phase 2)

This document is the authoritative contract for the `SemanticProfile` schema.
All enrichment prompts, parsers, vector indexers, and retrieval code must conform to it.

---

## Overview

Each title in the catalog receives exactly one `SemanticProfile`, produced by the LLM
enrichment pipeline and stored as a JSON column on the `Title` row in SQLite.
The profile is also exploded into per-element vectors in ChromaDB for semantic search.

---

## Schema

```json
{
  "themes": [
    { "concept": "string", "saliency": 0.0–1.0 }
  ],
  "characters": [
    { "role_descriptor": "string", "traits": ["string", ...], "saliency": 0.0–1.0 }
  ],
  "settings": [
    { "description": "string", "saliency": 0.0–1.0 }
  ],
  "narrative_devices": ["string", ...],
  "tone": ["string", ...]
}
```

### Field definitions

#### `themes` (list, 3–8 entries)

Core conceptual themes. Each has:

| Field | Type | Description |
|-------|------|-------------|
| `concept` | string | Evocative phrase describing the theme. **Specific, not generic.** "redemption through unlikely friendship" not "friendship". |
| `saliency` | float 0–1 | How central the theme is to the work. |

**Saliency calibration:**

| Score | Meaning |
|-------|---------|
| 1.0 | This theme IS the story. Remove it and the narrative collapses. |
| 0.8 | Very prominent. Central to multiple major scenes or character arcs. |
| 0.6 | Clearly present. A significant subplot or recurring motif. |
| 0.4 | Present but secondary. Colours the atmosphere or a minor arc. |
| 0.25 | **Minimum threshold.** Barely present. Do not include below this. |

The LLM is nudged toward the vocabulary in `backend/common/themes.py` but may invent new themes.
Invented themes (not in the vocabulary) are logged to `data/cache/new_themes.log` for periodic review.

#### `characters` (list, 2–5 entries)

Principal character archetypes. Each has:

| Field | Type | Description |
|-------|------|-------------|
| `role_descriptor` | string | Narrative role, **not the character's name**. "wrongly imprisoned man who never loses hope" not "Andy Dufresne". |
| `traits` | list[str] | 2–4 specific behavioral or personality traits (e.g. "resilient", "quietly subversive"). |
| `saliency` | float 0–1 | How prominent this character is. |

Only include characters whose archetype/role adds semantic value for search. Background characters should be omitted.

#### `settings` (list, 1–3 entries)

Time, place, and atmosphere. Each has:

| Field | Type | Description |
|-------|------|-------------|
| `description` | string | Specific phrase capturing place + time + feel. "1940s occupied France under Nazi surveillance" not "France". |
| `saliency` | float 0–1 | How central the setting is to the story's meaning. |

#### `narrative_devices` (list[str], 0–6 entries)

Structural and storytelling techniques as plain strings. Examples:
- `"non-linear timeline"`
- `"unreliable narrator"`
- `"frame narrative"`
- `"multiple POV"`
- `"in medias res"`
- `"epistolary structure"`
- `"slow burn"`

#### `tone` (list[str], 2–5 entries)

Emotional register and mood adjectives. Examples:
- `"bleak"`, `"hopeful"`, `"tense"`, `"melancholic"`, `"darkly comic"`, `"triumphant"`, `"unsettling"`, `"meditative"`

---

## ChromaDB Vector Representation

Each `SemanticProfile` is exploded into multiple ChromaDB documents (one per element).

| Element type | Document text | Default saliency |
|-------------|---------------|-----------------|
| theme | `concept` string | as extracted |
| character | `{role_descriptor}: {traits joined}` | as extracted |
| setting | `description` string | as extracted |
| device | device string | 0.7 |
| tone | all tone words joined | 0.6 |

**Collection:** `semantic_elements`  
**Metric:** cosine  
**Embedding model:** `all-MiniLM-L6-v2` (384-dim, normalized)

**Document ID format:** `{tmdb_id}_{element_type}_{index}` (e.g. `278_theme_0`)

**Metadata per document:**

```json
{
  "title_id": 278,
  "title_name": "The Shawshank Redemption",
  "year": 1994,
  "source_type": "theme",
  "saliency": 0.95,
  "raw_text": "redemption through unlikely friendship"
}
```

---

## Quality Rules

1. **Saliency floor:** never include elements with saliency < 0.25.
2. **No character names:** role descriptors must describe the narrative function, not name the character.
3. **Specificity:** vague single-word themes ("love", "war") are rejected in favour of specific phrases.
4. **Verification flag:** any theme/character element whose key words do not appear in the source text (title + plot + genres) is flagged in the enrichment log as a potential hallucination.

---

## Versioning

If the schema changes, bump the version in this doc and rerun enrichment + indexing from scratch.
The `--rebuild` flag on `scripts/run_indexing.py` wipes the ChromaDB collection before re-indexing.
