from __future__ import annotations

import math
import logging

from backend.ingestion.models import Title
from backend.query.models import HardFilters, HybridResult, MatchedElement

logger = logging.getLogger(__name__)

# Score formula per title:
#   final_score = vector_score  * VECTOR_W
#               + filter_bonus  * FILTER_W
#               + pop_prior     * POP_W
#
# vector_score: max(similarity * saliency) across matched elements (0–1)
# filter_bonus: normalized rating quality signal — min(1, rating/10). Rewards
#               intrinsically high-quality titles regardless of threshold.
# pop_prior:    log-dampened vote count normalized to [0,1] within the result
#               set — avoids blockbuster dominance while still breaking ties.
VECTOR_W = 0.75
FILTER_W = 0.15
POP_W = 0.10


def _popularity_prior(vote_count: int, max_votes: int) -> float:
    if max_votes <= 0:
        return 0.0
    return math.log10(vote_count + 10) / math.log10(max_votes + 10)


def _filter_bonus(title: Title) -> float:
    if title.tmdb_rating is None:
        return 0.0
    return min(1.0, title.tmdb_rating / 10.0)


def rank(
    title_rows: dict[int, Title],
    vector_scores: dict[int, float],
    matched_elements: dict[int, list[MatchedElement]],
    filters: HardFilters,
    top_k: int = 50,
) -> list[HybridResult]:
    """
    Fuse vector similarity, quality signal, and popularity into a ranked list.

    title_rows:       tmdb_id → Title ORM rows (with genres loaded)
    vector_scores:    tmdb_id → aggregated vector score (0–1)
    matched_elements: tmdb_id → list of top MatchedElement for explanations
    filters:          used to compute filter_bonus (currently uses rating)
    top_k:            maximum results to return
    """
    if not title_rows:
        return []

    max_votes = max((t.vote_count or 0) for t in title_rows.values())

    results: list[HybridResult] = []
    for tmdb_id, title in title_rows.items():
        vscore = vector_scores.get(tmdb_id, 0.0)
        fbonus = _filter_bonus(title)
        pop = _popularity_prior(title.vote_count or 0, max_votes)

        final = vscore * VECTOR_W + fbonus * FILTER_W + pop * POP_W

        results.append(HybridResult(
            tmdb_id=tmdb_id,
            title=title.title,
            year=title.year,
            tmdb_rating=title.tmdb_rating,
            vote_count=title.vote_count or 0,
            poster_url=title.poster_url,
            media_type=title.media_type,
            genres=[g.name for g in title.genres],
            plot_summary=title.plot_summary,
            director=title.director,
            final_score=round(final, 4),
            vector_score=round(vscore, 4),
            filter_bonus=round(fbonus, 4),
            matched_elements=matched_elements.get(tmdb_id, []),
        ))

    results.sort(key=lambda r: -r.final_score)
    return results[:top_k]
