"""
database/db.py
==============================================================================
Database manager — SQLite CRUD operations for the debate system.

Features:
  - Automatic schema creation on first run
  - Save debate results
  - Retrieve prediction history
  - Portfolio management
  - News caching
==============================================================================
"""

from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Dict, Generator, List, Optional

from sqlalchemy import create_engine, select, desc, insert, update, delete, func
from sqlalchemy.engine import Engine, Connection

from config.config import settings
from database.models import metadata, predictions, debate_history, news_cache, portfolio
from utils.logger import get_logger

logger = get_logger(__name__)


class DatabaseManager:
    """
    Manages all database operations for the Multi-Agent Debate System.

    Uses SQLAlchemy Core with SQLite for maximum portability.
    Thread-safe via connection pooling.
    """

    def __init__(self, db_url: str = None) -> None:
        db_url = db_url or settings.database_url
        self.engine: Engine = create_engine(
            db_url,
            connect_args={"check_same_thread": False},
            pool_pre_ping=True,
            echo=settings.debug,
        )
        self._init_db()
        logger.info("DatabaseManager initialised | url={}", db_url)

    def _init_db(self) -> None:
        """Create all tables if they don't exist."""
        metadata.create_all(self.engine)
        logger.info("Database schema initialised.")

    @contextmanager
    def _conn(self) -> Generator[Connection, None, None]:
        """Context manager for database connections with auto-commit."""
        with self.engine.begin() as conn:
            yield conn

    # ── Predictions ───────────────────────────────────────────────────────────

    def save_prediction(
        self,
        ticker: str,
        result_dict: Dict[str, Any],
        model_used: str = "llama3.2",
        rounds: int = 3,
        duration_seconds: float = 0.0,
    ) -> int:
        """
        Save a debate result to the predictions table.

        Args:
            ticker:           Stock symbol.
            result_dict:      DebateResult as dict.
            model_used:       Ollama model name.
            rounds:           Number of debate rounds.
            duration_seconds: Total pipeline duration.

        Returns:
            New prediction ID.
        """
        fd = result_dict.get("final_decision", {})
        md = result_dict.get("market_data", {})

        row = {
            "ticker": ticker,
            "company_name": md.get("company_name", ""),
            "current_price": md.get("current_price", 0.0),
            "investment_signal": fd.get("investment_signal", "HOLD"),
            "overall_score": fd.get("overall_score", 50.0),
            "bull_score": fd.get("bull_score", 50.0),
            "bear_score": fd.get("bear_score", 50.0),
            "neutral_score": fd.get("neutral_score", 50.0),
            "risk_score": fd.get("risk_score", 50.0),
            "risk_label": fd.get("risk_label", "MEDIUM"),
            "overall_confidence": fd.get("overall_confidence", 50.0),
            "buy_probability": fd.get("buy_probability", 0.5),
            "sell_probability": fd.get("sell_probability", 0.5),
            "trend_direction": fd.get("trend_direction", "NEUTRAL"),
            "short_explanation": fd.get("short_explanation", ""),
            "long_explanation": fd.get("long_explanation", ""),
            "model_used": model_used,
            "debate_rounds": rounds,
            "duration_seconds": duration_seconds,
            "sector": md.get("sector", ""),
            "industry": md.get("industry", ""),
        }

        with self._conn() as conn:
            result = conn.execute(insert(predictions).values(**row))
            pred_id = result.inserted_primary_key[0]

        # Save debate transcript
        self._save_debate_transcript(pred_id, ticker, result_dict)

        logger.info("✓ Prediction saved | id={} | {} | {}", pred_id, ticker, row["investment_signal"])
        return pred_id

    def _save_debate_transcript(
        self, pred_id: int, ticker: str, result_dict: Dict[str, Any]
    ) -> None:
        """Save individual agent responses to debate_history table."""
        transcript = result_dict.get("full_transcript", [])
        rows = []
        for round_data in transcript:
            round_num = round_data.get("round", 0)
            for agent_key in ("bull", "bear", "neutral"):
                agent_data = round_data.get(agent_key, {})
                if not agent_data:
                    continue
                rows.append({
                    "prediction_id": pred_id,
                    "ticker": ticker,
                    "round_number": round_num,
                    "agent_name": agent_data.get("agent_name", agent_key.capitalize()),
                    "reasoning": agent_data.get("reasoning", "")[:5000],
                    "summary": agent_data.get("summary", ""),
                    "score": agent_data.get("score", 50.0),
                    "confidence": agent_data.get("confidence", 50.0),
                    "raw_response": agent_data.get("raw_response", "")[:2000],
                    "latency_ms": agent_data.get("latency_ms", 0.0),
                })

        if rows:
            with self._conn() as conn:
                conn.execute(insert(debate_history), rows)

    def get_predictions(
        self,
        ticker: Optional[str] = None,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """
        Retrieve prediction history, optionally filtered by ticker.

        Args:
            ticker: Optional filter.
            limit:  Maximum rows to return.

        Returns:
            List of prediction dicts, newest first.
        """
        with self._conn() as conn:
            query = select(predictions).order_by(desc(predictions.c.created_at)).limit(limit)
            if ticker:
                query = query.where(predictions.c.ticker == ticker.upper())
            rows = conn.execute(query).fetchall()

        return [dict(row._mapping) for row in rows]

    def get_prediction_by_id(self, pred_id: int) -> Optional[Dict[str, Any]]:
        """Get a single prediction by ID."""
        with self._conn() as conn:
            row = conn.execute(
                select(predictions).where(predictions.c.id == pred_id)
            ).fetchone()
        return dict(row._mapping) if row else None

    def get_debate_transcript(self, pred_id: int) -> List[Dict[str, Any]]:
        """Get debate transcript for a prediction ID."""
        with self._conn() as conn:
            rows = conn.execute(
                select(debate_history)
                .where(debate_history.c.prediction_id == pred_id)
                .order_by(debate_history.c.round_number, debate_history.c.agent_name)
            ).fetchall()
        return [dict(row._mapping) for row in rows]

    # ── Portfolio ─────────────────────────────────────────────────────────────

    def add_to_portfolio(self, ticker: str, company_name: str = "") -> bool:
        """Add a ticker to the portfolio watchlist."""
        ticker = ticker.upper()
        try:
            with self._conn() as conn:
                # Upsert
                existing = conn.execute(
                    select(portfolio).where(portfolio.c.ticker == ticker)
                ).fetchone()

                if existing:
                    conn.execute(
                        update(portfolio)
                        .where(portfolio.c.ticker == ticker)
                        .values(is_active=True)
                    )
                else:
                    conn.execute(
                        insert(portfolio).values(ticker=ticker, company_name=company_name)
                    )
            logger.info("Portfolio: added {}", ticker)
            return True
        except Exception as exc:
            logger.error("Portfolio add failed for {}: {}", ticker, exc)
            return False

    def remove_from_portfolio(self, ticker: str) -> bool:
        """Deactivate a ticker in the portfolio."""
        ticker = ticker.upper()
        with self._conn() as conn:
            conn.execute(
                update(portfolio)
                .where(portfolio.c.ticker == ticker)
                .values(is_active=False)
            )
        return True

    def get_portfolio(self) -> List[Dict[str, Any]]:
        """Get all active portfolio tickers."""
        with self._conn() as conn:
            rows = conn.execute(
                select(portfolio)
                .where(portfolio.c.is_active == True)
                .order_by(portfolio.c.added_at)
            ).fetchall()
        return [dict(row._mapping) for row in rows]

    def update_portfolio_signal(self, ticker: str, signal: str, score: float) -> None:
        """Update the latest signal for a portfolio ticker."""
        from utils.helpers import utc_now
        with self._conn() as conn:
            conn.execute(
                update(portfolio)
                .where(portfolio.c.ticker == ticker.upper())
                .values(
                    last_signal=signal,
                    last_score=score,
                    last_analysed_at=utc_now(),
                )
            )

    # ── Statistics ────────────────────────────────────────────────────────────

    def get_statistics(self) -> Dict[str, Any]:
        """Return aggregate statistics for the history tab."""
        with self._conn() as conn:
            total = conn.execute(func.count(predictions.c.id)).scalar() or 0
            buy_count = conn.execute(
                func.count(predictions.c.id).filter(
                    predictions.c.investment_signal.in_(["BUY", "STRONG BUY"])
                )
            ).scalar() or 0
            sell_count = conn.execute(
                func.count(predictions.c.id).filter(
                    predictions.c.investment_signal.in_(["SELL", "STRONG SELL"])
                )
            ).scalar() or 0
            avg_score = conn.execute(func.avg(predictions.c.overall_score)).scalar() or 50.0
            correct = conn.execute(
                func.count(predictions.c.id).filter(predictions.c.prediction_correct == True)
            ).scalar() or 0
            with_outcome = conn.execute(
                func.count(predictions.c.id).filter(predictions.c.prediction_correct.is_not(None))
            ).scalar() or 0

        accuracy = (correct / with_outcome * 100) if with_outcome > 0 else None

        return {
            "total_predictions": total,
            "buy_signals": buy_count,
            "sell_signals": sell_count,
            "hold_signals": total - buy_count - sell_count,
            "average_score": round(float(avg_score), 2),
            "accuracy_pct": round(accuracy, 1) if accuracy is not None else None,
        }


# ── Singleton instance ─────────────────────────────────────────────────────────
db = DatabaseManager()
