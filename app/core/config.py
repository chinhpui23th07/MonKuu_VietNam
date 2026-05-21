"""
description: Cấu hình hệ thống — load từ .env tại workspace root.
Tương đương Monkuu0602/Monkuu/app/core/config.py.
"""
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


# Path tới .env (root project, ngang cấp với folder app/)
ENV_FILE = Path(__file__).resolve().parent.parent.parent / ".env"


class Settings(BaseSettings):
    # LLM (Groq free tier — tương thích OpenAI SDK)
    groq_api_key: str
    llm_base_url: str = "https://api.groq.com/openai/v1"
    default_model: str = "llama-3.3-70b-versatile"

    # PostgreSQL / PostGIS
    pghost: str = "localhost"
    pgport: int = 5433
    pgdatabase: str = "vietnam_gis"
    pguser: str = "postgres"
    pgpassword: str

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
    )


settings = Settings()
