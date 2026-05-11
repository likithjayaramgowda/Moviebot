from __future__ import annotations

import logging
from collections import defaultdict

import chromadb
from sentence_transformers import SentenceTransformer

from backend.enrichment.models import SemanticProfile

logger = logging.getLogger(__name__)

_COLLECTION_NAME = "semantic_elements"
_EMBED_MODEL = "all-MiniLM-L6-v2"
_DEFAULT_DEVICE_SALIENCY = 0.7
_DEFAULT_TONE_SALIENCY = 0.6


class VectorIndex:
    """
    ChromaDB-backed vector index.

    One ChromaDB document per semantic element (theme, character, setting,
    narrative device, tone).  Many vectors per title — this is intentional.

    Document ID format: {tmdb_id}_{element_type}_{index}
    """

    def __init__(self, persist_dir: str, embedder: SentenceTransformer | None = None) -> None:
        self._chroma = chromadb.PersistentClient(path=persist_dir)
        self._collection = self._chroma.get_or_create_collection(
            _COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )
        self._embedder: SentenceTransformer = embedder or SentenceTransformer(_EMBED_MODEL)
        logger.info("VectorIndex ready — %d documents in collection", self._collection.count())

    # ------------------------------------------------------------------
    # Indexing
    # ------------------------------------------------------------------

    def add_profile(
        self,
        tmdb_id: int,
        title_name: str,
        year: int | None,
        profile: SemanticProfile,
    ) -> int:
        """
        Explode a SemanticProfile into per-element ChromaDB documents.
        Returns the number of vectors upserted.
        """
        elements: list[tuple[str, str, float]] = []  # (element_type, text, saliency)

        for theme in profile.themes:
            if theme.saliency >= 0.25:
                elements.append(("theme", theme.concept, theme.saliency))

        for char in profile.characters:
            if char.saliency >= 0.25:
                text = f"{char.role_descriptor}: {', '.join(char.traits)}"
                elements.append(("character", text, char.saliency))

        for setting in profile.settings:
            if setting.saliency >= 0.25:
                elements.append(("setting", setting.description, setting.saliency))

        for device in profile.narrative_devices:
            elements.append(("device", device, _DEFAULT_DEVICE_SALIENCY))

        if profile.tone:
            tone_text = " ".join(profile.tone)
            elements.append(("tone", tone_text, _DEFAULT_TONE_SALIENCY))

        if not elements:
            logger.warning("tmdb_id=%s produced zero indexable elements", tmdb_id)
            return 0

        texts = [e[1] for e in elements]
        embeddings = self._embedder.encode(
            texts, normalize_embeddings=True, show_progress_bar=False
        ).tolist()

        # Build per-element-type counters for unique IDs
        type_counts: dict[str, int] = defaultdict(int)
        ids, docs, metas = [], [], []
        for embedding, (etype, text, saliency) in zip(embeddings, elements):
            idx = type_counts[etype]
            type_counts[etype] += 1
            ids.append(f"{tmdb_id}_{etype}_{idx}")
            docs.append(text)
            metas.append({
                "title_id": tmdb_id,
                "title_name": title_name,
                "year": year or 0,
                "source_type": etype,
                "saliency": saliency,
                "raw_text": text,
            })

        self._collection.upsert(ids=ids, documents=docs, embeddings=embeddings, metadatas=metas)
        return len(ids)

    def delete_title(self, tmdb_id: int) -> None:
        """Remove all vectors for a single title (used by --rebuild-one)."""
        results = self._collection.get(where={"title_id": tmdb_id})
        if results["ids"]:
            self._collection.delete(ids=results["ids"])

    def rebuild(self) -> None:
        """Wipe and recreate the collection (used by run_indexing --rebuild)."""
        self._chroma.delete_collection(_COLLECTION_NAME)
        self._collection = self._chroma.get_or_create_collection(
            _COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )
        logger.info("Collection rebuilt (empty)")

    # ------------------------------------------------------------------
    # Querying
    # ------------------------------------------------------------------

    def query_elements(
        self,
        text: str,
        n_results: int = 100,
        candidate_ids: set[int] | None = None,
    ) -> list[tuple[int, float, float]]:
        """
        Embed query text and return raw element matches.

        Args:
            candidate_ids: when provided, restrict search to these tmdb_ids (filter-first path).
        Returns: list of (title_id, cosine_similarity, saliency)
        """
        total = self._collection.count()
        if total == 0:
            return []

        n = min(n_results, total)
        embedding = self._embedder.encode(
            [text], normalize_embeddings=True, show_progress_bar=False
        )[0].tolist()

        kwargs: dict = {
            "query_embeddings": [embedding],
            "n_results": n,
            "include": ["metadatas", "distances"],
        }
        if candidate_ids:
            kwargs["where"] = {"title_id": {"$in": list(candidate_ids)}}

        results = self._collection.query(**kwargs)

        items: list[tuple[int, float, float]] = []
        for distance, meta in zip(results["distances"][0], results["metadatas"][0]):
            title_id = int(meta["title_id"])
            saliency = float(meta.get("saliency", 1.0))
            # cosine metric → distance ∈ [0, 2]; similarity = 1 − distance
            similarity = max(0.0, 1.0 - distance)
            items.append((title_id, similarity, saliency))

        return items

    def query_elements_rich(
        self,
        text: str,
        n_results: int = 100,
        candidate_ids: set[int] | None = None,
    ) -> list[dict]:
        """
        Like query_elements but returns full metadata for explainability.

        Returns: list of dicts with keys: title_id, similarity, saliency, element_type, raw_text
        """
        total = self._collection.count()
        if total == 0:
            return []

        n = min(n_results, total)
        embedding = self._embedder.encode(
            [text], normalize_embeddings=True, show_progress_bar=False
        )[0].tolist()

        kwargs: dict = {
            "query_embeddings": [embedding],
            "n_results": n,
            "include": ["metadatas", "distances"],
        }
        if candidate_ids:
            kwargs["where"] = {"title_id": {"$in": list(candidate_ids)}}

        results = self._collection.query(**kwargs)

        items = []
        for distance, meta in zip(results["distances"][0], results["metadatas"][0]):
            similarity = max(0.0, 1.0 - distance)
            items.append({
                "title_id": int(meta["title_id"]),
                "similarity": similarity,
                "saliency": float(meta.get("saliency", 1.0)),
                "element_type": str(meta.get("source_type", "unknown")),
                "raw_text": str(meta.get("raw_text", "")),
            })
        return items

    @staticmethod
    def aggregate_to_titles(
        items: list[tuple[int, float, float]],
        top_k: int = 10,
    ) -> list[tuple[int, float]]:
        """
        Aggregate per-element results to per-title scores.

        Score = max(similarity × saliency) across all elements for a title.
        Returns: sorted list of (title_id, score) — best first.
        """
        title_scores: dict[int, float] = defaultdict(float)
        for title_id, sim, saliency in items:
            score = sim * saliency
            if score > title_scores[title_id]:
                title_scores[title_id] = score

        return sorted(title_scores.items(), key=lambda x: -x[1])[:top_k]

    def search(self, text: str, top_k: int = 10) -> list[tuple[int, float]]:
        """End-to-end: embed query → retrieve elements → aggregate to title list."""
        items = self.query_elements(text, n_results=top_k * 10)
        return self.aggregate_to_titles(items, top_k=top_k)

    # ------------------------------------------------------------------
    # Stats
    # ------------------------------------------------------------------

    def count(self) -> int:
        return self._collection.count()

    def all_title_ids(self) -> set[int]:
        results = self._collection.get(include=["metadatas"])
        return {int(m["title_id"]) for m in results["metadatas"]}


# Singleton accessor (lazy-init)
_instance: VectorIndex | None = None


def get_vector_index(persist_dir: str | None = None) -> VectorIndex:
    global _instance
    if _instance is None:
        if persist_dir is None:
            from backend.common.config import get_settings
            persist_dir = get_settings().chroma_persist_dir
        _instance = VectorIndex(persist_dir)
    return _instance
