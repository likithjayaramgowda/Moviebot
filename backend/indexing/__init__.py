"""
indexing — Layer 3: populate both indexes from enrichment output.

Modules:
    chroma_client.py  ChromaDB PersistentClient factory + collection accessor
    embedder.py       sentence-transformers all-MiniLM-L6-v2 wrapper
    vector_writer.py  expand SemanticProfile → per-element docs, embed, upsert to ChromaDB
    sqlite_writer.py  update derived/computed columns on the Title row post-enrichment
    pipeline.py       orchestrates embedder + vector_writer for all enriched titles

Entry point: scripts/run_indexing.py (--rebuild flag wipes the ChromaDB collection first)
"""
