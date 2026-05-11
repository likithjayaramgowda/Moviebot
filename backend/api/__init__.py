"""
api — FastAPI application and route definitions.

Modules:
    main.py              App factory, middleware, startup/shutdown lifecycle
    routers/search.py    POST /search, POST /refine
    routers/titles.py    GET /titles/{id}, GET /titles/{id}/profile
    dependencies.py      FastAPI dependency injection (DB session, LLM client, etc.)
"""
