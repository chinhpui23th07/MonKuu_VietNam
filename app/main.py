"""
description: FastAPI entry point cho Monkuu Vietnam.
Tương đương Monkuu0602/Monkuu/app/main.py.

Cách chạy:
    cd d:\\MonKuu
    uvicorn app.main:app --reload --port 8000

Truy cập:
    http://localhost:8000/docs       (Swagger UI tương tác)
    http://localhost:8000/v1/health-check
    POST http://localhost:8000/v1/chat   {"user_query": "..."}
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import v1
from app.core.config import settings


app = FastAPI(
    title="Monkuu Vietnam API",
    description=(
        "LLM-powered NL2SQL interface cho dữ liệu địa lý Việt Nam. "
        "Theo paper Monkuu (Yu et al. 2025) — adapt cho VN với GADM + OSM."
    ),
    version="1.0.0",
)

app.include_router(v1.router, prefix="/v1")

# CORS cho frontend local
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root():
    return {
        "name": "Monkuu Vietnam API",
        "docs": "/docs",
        "endpoints": {
            "chat": "POST /v1/chat",
            "health": "GET /v1/health-check",
        },
        "default_model": settings.default_model,
        "database": settings.pgdatabase,
    }
