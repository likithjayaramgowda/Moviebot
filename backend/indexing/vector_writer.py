"""
vector_writer.py — Expand SemanticProfile into per-element ChromaDB documents.

For each title with a semantic_profile:
    for element_type in [themes, characters, settings, devices, tone]:
        for i, element in enumerate(profile[element_type]):
            text = element["label"]  (or element["archetype"] for characters)
            doc_id = f"{tmdb_id}_{element_type}_{i}"
            embedding = embedder.encode([text])[0]
            collection.upsert(id=doc_id, embedding=embedding,
                              document=text, metadata={...})

Saliency-filtered: elements with saliency < SALIENCY_THRESHOLD are skipped.
"""
from __future__ import annotations


# Implemented in Phase 3.
