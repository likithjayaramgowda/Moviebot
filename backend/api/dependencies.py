"""
dependencies.py — FastAPI dependency injection providers.

Will provide:
    get_db()         async generator → AsyncSession (from common.db)
    get_llm()        LLMClient singleton (from common.llm_client)
    get_embedder()   Embedder singleton (from indexing.embedder)
    get_collection() ChromaDB collection (from indexing.chroma_client)
"""
from __future__ import annotations


# Implemented in Phase 4 when routes are wired up.
