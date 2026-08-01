"""
database/models.py
==============================================================================
SQLite database schema definitions using SQLAlchemy Core.

Tables:
  - predictions:     One row per analysis run with final decision
  - debate_history:  Full debate transcript per run
  - news_cache:      Cached news articles per ticker
  - portfolio:       User watchlist / portfolio entries
==============================================================================
"""

from __future__ import annotations

from sqlalchemy import (
    Column,
    Float,
    Integer,
    String,
    Text,
    Boolean,
    DateTime,
    MetaData,
    Table,
    create_engine,
    func,
)

# ── Metadata registry ──────────────────────────────────────────────────────────
metadata = MetaData()


# ── predictions table ──────────────────────────────────────────────────────────
predictions = Table(
    "predictions",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("ticker", String(20), nullable=False, index=True),
    Column("company_name", String(255), default=""),
    Column("current_price", Float, default=0.0),
    Column("investment_signal", String(50), default="HOLD"),
    Column("overall_score", Float, default=50.0),
    Column("bull_score", Float, default=50.0),
    Column("bear_score", Float, default=50.0),
    Column("neutral_score", Float, default=50.0),
    Column("risk_score", Float, default=50.0),
    Column("risk_label", String(20), default="MEDIUM"),
    Column("overall_confidence", Float, default=50.0),
    Column("buy_probability", Float, default=0.5),
    Column("sell_probability", Float, default=0.5),
    Column("trend_direction", String(20), default="NEUTRAL"),
    Column("short_explanation", Text, default=""),
    Column("long_explanation", Text, default=""),
    Column("model_used", String(100), default="llama3.2"),
    Column("debate_rounds", Integer, default=3),
    Column("duration_seconds", Float, default=0.0),
    Column("created_at", DateTime, server_default=func.now()),
    Column("sector", String(100), default=""),
    Column("industry", String(100), default=""),
    # Actual movement (filled in later for accuracy tracking)
    Column("actual_price_after_24h", Float, nullable=True),
    Column("actual_movement", String(20), nullable=True),  # UP / DOWN / FLAT
    Column("prediction_correct", Boolean, nullable=True),
)


# ── debate_history table ───────────────────────────────────────────────────────
debate_history = Table(
    "debate_history",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("prediction_id", Integer, nullable=False, index=True),
    Column("ticker", String(20), nullable=False),
    Column("round_number", Integer, nullable=False),
    Column("agent_name", String(100), nullable=False),
    Column("reasoning", Text, default=""),
    Column("summary", Text, default=""),
    Column("score", Float, default=50.0),
    Column("confidence", Float, default=50.0),
    Column("raw_response", Text, default=""),
    Column("latency_ms", Float, default=0.0),
    Column("created_at", DateTime, server_default=func.now()),
)


# ── news_cache table ───────────────────────────────────────────────────────────
news_cache = Table(
    "news_cache",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("ticker", String(20), nullable=False, index=True),
    Column("article_id", String(50), nullable=False, unique=True),
    Column("title", String(1000), default=""),
    Column("url", String(2000), default=""),
    Column("source", String(255), default=""),
    Column("published_at", String(100), default=""),
    Column("summary", Text, default=""),
    Column("sentiment", String(20), default="NEUTRAL"),
    Column("sentiment_score", Float, default=0.0),
    Column("cached_at", DateTime, server_default=func.now()),
)


# ── portfolio table ────────────────────────────────────────────────────────────
portfolio = Table(
    "portfolio",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("ticker", String(20), nullable=False, unique=True),
    Column("company_name", String(255), default=""),
    Column("added_at", DateTime, server_default=func.now()),
    Column("last_signal", String(50), default="HOLD"),
    Column("last_score", Float, default=50.0),
    Column("last_analysed_at", DateTime, nullable=True),
    Column("notes", Text, default=""),
    Column("is_active", Boolean, default=True),
)
