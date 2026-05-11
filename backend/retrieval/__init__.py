"""
retrieval — Layer 4 (part 2): hybrid retrieval engine.

Modules:
    filter_retriever.py  SQLAlchemy query builder from HardFilter list
    vector_retriever.py  ChromaDB ANN search per soft intent phrase; groups by title_id
    ranker.py            Fuse filter and vector scores → ranked HybridResult list
    hybrid.py            Choose filter-first vs search-first based on filter selectivity

The retrieval layer is the ONLY place that talks to both SQLite and ChromaDB simultaneously.
"""
