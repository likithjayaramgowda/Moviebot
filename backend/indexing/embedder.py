"""
embedder.py — Local sentence-transformers embedding wrapper.

Model: all-MiniLM-L6-v2 (384-dim, ~80MB, runs on CPU)

Provides:
    Embedder
        def encode(texts: list[str]) -> list[list[float]]
            Batch-encodes texts. Normalizes embeddings (cosine similarity ready).

    get_embedder() -> Embedder
        Singleton factory — loads model once per process.

Model weights are downloaded automatically by sentence-transformers on first use
to the HuggingFace cache (~/.cache/huggingface/hub/).
"""
from __future__ import annotations


# Implemented in Phase 3.
