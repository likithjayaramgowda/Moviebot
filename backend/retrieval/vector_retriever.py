from __future__ import annotations

import logging

from backend.indexing.vector import VectorIndex
from backend.query.models import MatchedElement

logger = logging.getLogger(__name__)


def search_semantic(
    index: VectorIndex,
    semantic_intent: str,
    candidate_ids: set[int] | None = None,
    n_results: int = 300,
) -> tuple[dict[int, float], dict[int, list[MatchedElement]]]:
    """
    Run vector search and return per-title aggregated scores and best matched elements.

    Filter-first: pass candidate_ids to restrict search to that set.
    Search-first: pass candidate_ids=None to search globally.

    Returns:
        scores:   dict[tmdb_id, float]  — max(similarity * saliency) per title
        elements: dict[tmdb_id, list[MatchedElement]]  — top elements per title (for "why")
    """
    if not semantic_intent.strip():
        return {}, {}

    items = index.query_elements_rich(
        semantic_intent,
        n_results=n_results,
        candidate_ids=candidate_ids,
    )

    scores: dict[int, float] = {}
    # Track best element per (title, element_type) to avoid duplicate explanations
    best_per_title: dict[int, dict[str, MatchedElement]] = {}

    for item in items:
        tmdb_id = item["title_id"]
        similarity = item["similarity"]
        saliency = item["saliency"]
        etype = item["element_type"]
        text = item["raw_text"]
        score = similarity * saliency

        if score > scores.get(tmdb_id, 0.0):
            scores[tmdb_id] = score

        if tmdb_id not in best_per_title:
            best_per_title[tmdb_id] = {}

        existing = best_per_title[tmdb_id].get(etype)
        if existing is None or score > (existing.similarity * existing.saliency):
            best_per_title[tmdb_id][etype] = MatchedElement(
                element_type=etype,
                text=text,
                saliency=saliency,
                similarity=similarity,
            )

    elements: dict[int, list[MatchedElement]] = {
        tmdb_id: sorted(
            type_map.values(),
            key=lambda e: e.similarity * e.saliency,
            reverse=True,
        )[:3]  # top 3 explaining elements per title
        for tmdb_id, type_map in best_per_title.items()
    }

    return scores, elements
