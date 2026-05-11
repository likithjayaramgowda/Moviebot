"""
common — shared infrastructure used by all backend layers.

Modules:
    config.py      pydantic-settings Config; single source of truth for env vars
    db.py          SQLAlchemy async engine + session factory
    llm_client.py  Abstract LLMClient + GeminiLLMClient factory (swappable to Groq)
    constants.py   Controlled vocabularies (genres, media types, element types)
    logging.py     Structured logging setup
"""
