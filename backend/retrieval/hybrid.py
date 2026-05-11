from __future__ import annotations

import logging

from sqlalchemy.ext.asyncio import AsyncSession

from backend.indexing.vector import VectorIndex
from backend.query.models import HardFilters, HybridResult, IntentSchema
from backend.retrieval.filter_retriever import (
    count_candidates,
    get_candidate_tmdb_ids,
    get_filter_candidates_with_titles,
    get_titles_by_tmdb_ids,
)
from backend.retrieval.ranker import rank
from backend.retrieval.vector_retriever import search_semantic

logger = logging.getLogger(__name__)

# Routing thresholds (number of titles passing hard filters):
#   < FILTER_FIRST_MAX  → filter-first: restrict vector search to candidate set
#   > SEARCH_FIRST_MIN  → search-first: vector search globally, filter post-hoc
#   between             → try both: run search-first (simpler, better recall for mid ranges)
FILTER_FIRST_MAX = 200
SEARCH_FIRST_MIN = 5000


async def hybrid_search(
    intent: IntentSchema,
    session: AsyncSession,
    index: VectorIndex,
    top_k: int = 50,
) -> list[HybridResult]:
    """
    Main hybrid search entry point.

    Routes between filter-first and search-first based on candidate cardinality.
    Falls back to pure filter search when the vector index is empty or
    when semantic_intent is blank.
    """
    filters = intent.hard_filters
    semantic = intent.semantic_intent.strip()

    # ------------------------------------------------------------------
    # Fast path: no vector index or no semantic intent → pure filter sort
    # ------------------------------------------------------------------
    if index.count() == 0 or not semantic:
        logger.debug("hybrid_search: pure filter path (index=%d, intent=%r)", index.count(), semantic)
        titles = await get_filter_candidates_with_titles(session, filters, limit=top_k)
        title_rows = {t.tmdb_id: t for t in titles}
        return rank(title_rows, {}, {}, filters, top_k)

    # ------------------------------------------------------------------
    # Estimate selectivity of hard filters
    # ------------------------------------------------------------------
    if filters.is_empty():
        candidate_count = index.count() // 10  # approximate titles from element count
    else:
        candidate_count = await count_candidates(session, filters)

    logger.debug(
        "hybrid_search: candidate_count=%d, semantic=%r", candidate_count, semantic[:60]
    )

    # ------------------------------------------------------------------
    # Filter-first: small candidate set — vector search within it
    # ------------------------------------------------------------------
    if candidate_count <= FILTER_FIRST_MAX and not filters.is_empty():
        candidate_ids = await get_candidate_tmdb_ids(session, filters)
        if not candidate_ids:
            return []

        indexed_candidates = candidate_ids & index.all_title_ids()
        if not indexed_candidates:
            # Candidates exist in SQL but none are indexed — fall back to filter sort
            titles = await get_filter_candidates_with_titles(session, filters, limit=top_k)
            title_rows = {t.tmdb_id: t for t in titles}
            return rank(title_rows, {}, {}, filters, top_k)

        vector_scores, matched_elements = search_semantic(
            index, semantic, candidate_ids=indexed_candidates, n_results=len(indexed_candidates) * 5
        )

        # Include all candidates in ranking (even those with no vector match)
        all_ids = list(candidate_ids)
        title_rows = await get_titles_by_tmdb_ids(session, all_ids)
        return rank(title_rows, vector_scores, matched_elements, filters, top_k)

    # ------------------------------------------------------------------
    # Search-first: large/empty candidate set — global vector search, then filter
    # ------------------------------------------------------------------
    vector_scores, matched_elements = search_semantic(
        index, semantic, candidate_ids=None, n_results=top_k * 15
    )

    if not vector_scores:
        # Vector index has no matches — fall back to filter sort
        titles = await get_filter_candidates_with_titles(session, filters, limit=top_k)
        title_rows = {t.tmdb_id: t for t in titles}
        return rank(title_rows, {}, {}, filters, top_k)

    # Post-hoc filter: keep only vector hits that also pass hard filters
    top_vector_ids = list(vector_scores.keys())
    title_rows = await get_titles_by_tmdb_ids(session, top_vector_ids)

    if not filters.is_empty():
        # Apply filters in Python against the fetched Title rows
        title_rows = _apply_filters_in_memory(title_rows, filters)

    return rank(title_rows, vector_scores, matched_elements, filters, top_k)


def _apply_filters_in_memory(
    title_rows: dict[int, object],
    filters: HardFilters,
) -> dict[int, object]:
    """Post-hoc filter pass for search-first path."""
    from backend.ingestion.models import Title
    kept = {}
    for tmdb_id, title in title_rows.items():
        t: Title = title  # type: ignore[assignment]
        if filters.genres:
            title_genres = {g.name for g in t.genres}
            if not any(g in title_genres for g in filters.genres):
                continue
        if filters.year_min and t.year and t.year < filters.year_min:
            continue
        if filters.year_max and t.year and t.year > filters.year_max:
            continue
        if filters.rating_min and t.tmdb_rating and t.tmdb_rating < filters.rating_min:
            continue
        if filters.content_type and t.media_type != filters.content_type:
            continue
        if filters.language and t.language != filters.language:
            continue
        kept[tmdb_id] = title
    return kept
