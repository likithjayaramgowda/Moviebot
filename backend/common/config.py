from __future__ import annotations

from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    tmdb_api_key: str = ""
    groq_api_key: str = ""
    openrouter_api_key: str = ""
    database_url: str = "sqlite+aiosqlite:///./data/moviebot.db"
    chroma_persist_dir: str = "./data/chroma"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @field_validator("database_url")
    @classmethod
    def coerce_sqlite_driver(cls, v: str) -> str:
        # Ensure async driver is used even if user wrote plain sqlite:///
        if v.startswith("sqlite:///") and "aiosqlite" not in v:
            return v.replace("sqlite:///", "sqlite+aiosqlite:///", 1)
        return v


@lru_cache
def get_settings() -> Settings:
    return Settings()
