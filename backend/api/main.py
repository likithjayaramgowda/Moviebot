from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.common.db import create_all
from backend.api.routers import search, titles


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Ensure data directory and DB tables exist before handling requests
    Path("data").mkdir(exist_ok=True)
    await create_all()
    yield


app = FastAPI(title="Moviebot API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(search.router)
app.include_router(titles.router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
