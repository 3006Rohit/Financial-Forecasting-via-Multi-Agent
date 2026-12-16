"""
api/main.py
==============================================================================
FastAPI application entry point.

Endpoints:
  POST /forecast                — Full pipeline
  POST /debate                  — Debate only
  GET  /technical/{ticker}      — Technical indicators
  GET  /fundamentals/{ticker}   — Company fundamentals
  GET  /sentiment/{ticker}      — Sentiment analysis
  GET  /history                 — Prediction history
  GET  /report/{ticker}         — Latest report for ticker
  GET  /health                  — Health check / API status
  GET  /docs                    — Swagger UI (auto-generated)

Run with:
  uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
==============================================================================
"""

from __future__ import annotations

import time
from contextlib import asynccontextmanager
from pathlib import Path

import requests
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from api.routes import forecast as forecast_routes
from api.routes import technical as technical_routes
from api.routes import fundamentals as fundamentals_routes
from api.routes import sentiment as sentiment_routes
from api.routes import history as history_routes
from api.schemas import APIStatusResponse
from config.config import settings
from database.db import db
from utils.cache import get_cache_stats
from utils.logger import get_logger

logger = get_logger(__name__)


# ── Lifespan ───────────────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown events."""
    logger.info("🚀 Starting Multi-Agent Debate System API v{}", settings.app_version)
    logger.info("   Model: {} | Rounds: {}", settings.default_llm_model, settings.debate_rounds)
    if settings.active_llm_provider == "gemini":
        logger.info("Gemini is the configured LLM provider.")
        yield
        return

    # Verify Ollama is reachable
    try:
        resp = requests.get(f"{settings.ollama_base_url}/api/tags", timeout=5)
        if resp.ok:
            models = [m["name"] for m in resp.json().get("models", [])]
            logger.info("✓ Ollama connected | Available models: {}", models)
        else:
            logger.warning("⚠ Ollama responded with status {}", resp.status_code)
    except Exception as exc:
        logger.warning("⚠ Ollama not reachable: {}. Make sure `ollama serve` is running.", exc)

    yield

    logger.info("👋 Shutting down API.")


# ── App Factory ────────────────────────────────────────────────────────────────
app = FastAPI(
    title="Multi-Agent Debate System for Financial Forecasting",
    description=(
        "AI-powered stock analysis using three LLM agents (Bullish, Bearish, Neutral) "
        "debating in a structured LangGraph pipeline before generating investment recommendations."
    ),
    version=settings.app_version,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)


# ── CORS ───────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Request Timing Middleware ──────────────────────────────────────────────────
@app.middleware("http")
async def add_timing_header(request: Request, call_next):
    start = time.time()
    response = await call_next(request)
    duration = (time.time() - start) * 1000
    response.headers["X-Response-Time-Ms"] = f"{duration:.1f}"
    return response


# ── Routers ────────────────────────────────────────────────────────────────────
app.include_router(forecast_routes.router, tags=["Analysis"])
app.include_router(technical_routes.router, tags=["Data"])
app.include_router(fundamentals_routes.router, tags=["Data"])
app.include_router(sentiment_routes.router, tags=["Data"])
app.include_router(history_routes.router, tags=["History"])


# ── Health Check ───────────────────────────────────────────────────────────────
@app.get(
    "/health",
    response_model=APIStatusResponse,
    summary="API health check",
    tags=["System"],
)
def health_check():
    """Return API status, Ollama connectivity, and cache stats."""
    # Check Ollama
    provider = settings.active_llm_provider
    ollama_status = "disabled"
    if provider == "gemini":
        llm_status = "configured" if settings.gemini_api_key.get_secret_value().strip() else "missing_key"
    else:
        try:
            resp = requests.get(f"{settings.ollama_base_url}/api/tags", timeout=5)
            ollama_status = "connected" if resp.ok else f"error:{resp.status_code}"
        except requests.RequestException:
            ollama_status = "disconnected"
        llm_status = ollama_status

    # Check DB
    db_status = "ok"
    try:
        db.get_statistics()
    except Exception as exc:
        db_status = f"error:{exc}"

    return APIStatusResponse(
        status="ok",
        version=settings.app_version,
        ollama_status=ollama_status,
        llm_provider=provider,
        llm_status=llm_status,
        model=settings.default_llm_model,
        database_status=db_status,
        cache_stats=get_cache_stats(),
    )


# ── Root ───────────────────────────────────────────────────────────────────────
@app.get("/", tags=["System"])
async def root():
    return {
        "message": "Multi-Agent Debate System API",
        "version": settings.app_version,
        "docs": "/docs",
        "health": "/health",
    }


# ── Exception Handler ──────────────────────────────────────────────────────────
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error("Unhandled exception on {}: {}", request.url, exc, exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error", "error": str(exc)},
    )


# Serve the compiled React app from the same origin as the API.
dashboard_dist = Path(__file__).resolve().parents[1] / "frontend" / "dist"
if (dashboard_dist / "index.html").is_file():
    app.mount("/dashboard", StaticFiles(directory=dashboard_dist, html=True), name="dashboard")


# ── CLI Entry Point ────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "api.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.api_reload,
        log_level=settings.log_level.lower(),
    )
