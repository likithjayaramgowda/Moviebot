from __future__ import annotations

import hashlib
import logging
from pathlib import Path

from backend.enrichment.models import SemanticProfile

logger = logging.getLogger(__name__)

_CACHE_DIR = Path("data/cache/enrichment")
_NEW_THEMES_LOG = Path("data/cache/new_themes.log")


def _cache_path(tmdb_id: int, content_hash: str) -> Path:
    return _CACHE_DIR / f"{tmdb_id}_{content_hash}.json"


def compute_content_hash(title: str, year: int | None, plot: str | None) -> str:
    """Stable hash of the source content used for enrichment."""
    text = f"{title}|{year or ''}|{plot or ''}"
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def get_cached(tmdb_id: int, content_hash: str) -> SemanticProfile | None:
    path = _cache_path(tmdb_id, content_hash)
    if not path.exists():
        return None
    try:
        return SemanticProfile.model_validate_json(path.read_text(encoding="utf-8"))
    except Exception as exc:
        logger.warning("Corrupt cache entry %s — will re-enrich: %s", path.name, exc)
        path.unlink(missing_ok=True)
        return None


def set_cached(tmdb_id: int, content_hash: str, profile: SemanticProfile) -> None:
    _CACHE_DIR.mkdir(parents=True, exist_ok=True)
    _cache_path(tmdb_id, content_hash).write_text(
        profile.model_dump_json(indent=2), encoding="utf-8"
    )


def log_new_themes(tmdb_id: int, title: str, new_themes: list[str]) -> None:
    """Log themes the LLM invented (not in the seed vocabulary) for periodic review."""
    if not new_themes:
        return
    _CACHE_DIR.mkdir(parents=True, exist_ok=True)
    with _NEW_THEMES_LOG.open("a", encoding="utf-8") as f:
        for theme in new_themes:
            f.write(f"{tmdb_id}\t{title}\t{theme}\n")
