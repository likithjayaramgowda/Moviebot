"""
chroma_client.py — ChromaDB client and collection factory.

Provides:
    get_chroma_client() -> chromadb.PersistentClient
        Reads chroma_persist_dir from config. Singleton per process.

    get_collection() -> chromadb.Collection
        Returns (or creates) the "semantic_elements" collection.
        Embedding function: None (we supply pre-computed embeddings).

Collection schema:
    id:       "{tmdb_id}_{element_type}_{index}"
    document: the text of the semantic element
    metadata: { title_id, element_type, saliency, title_name }
    embedding: float[384]  (all-MiniLM-L6-v2 output)
"""
from __future__ import annotations


# Implemented in Phase 3.
