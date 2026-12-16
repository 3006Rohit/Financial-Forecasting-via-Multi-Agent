"""
debate/engine.py
==============================================================================
High-level debate orchestration engine.

Responsibilities:
  1. Collect all market data (price, fundamentals, technicals, news, sentiment)
  2. Prepare the structured market_context dict for LLM injection
  3. Run the LangGraph debate pipeline
  4. Store results in SQLite
  5. Return a complete DebateResult

This is the PRIMARY entry point for triggering a full analysis.
==============================================================================
"""

from __future__ import annotations

import dataclasses
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from config.config import settings
from services.market_data import MarketDataService
from services.fundamentals import FundamentalsService
from services.news import NewsService
from services.sentiment import SentimentService
from technical.indicators import TechnicalIndicators
from technical.signals import SignalGenerator
from graph.debate_graph import build_debate_graph
from graph.state import DebateState
from agents.decision_agent import FinalDecision
from utils.helpers import utc_now_str
from utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class DebateResult:
    """Complete result of a debate pipeline run."""
    ticker: str
    final_decision: Optional[FinalDecision] = None
    market_data: Dict[str, Any] = field(default_factory=dict)
    indicators: Dict[str, Any] = field(default_factory=dict)
    indicator_signals: List[Dict] = field(default_factory=list)
    fundamentals: Dict[str, Any] = field(default_factory=dict)
    news_articles: List[Dict] = field(default_factory=list)
    sentiment: Dict[str, Any] = field(default_factory=dict)
    full_transcript: List[Dict] = field(default_factory=list)
    debate_history: List[str] = field(default_factory=list)
    technical_score: float = 50.0
    technical_overall: str = "NEUTRAL"
    started_at: str = field(default_factory=utc_now_str)
    completed_at: str = ""
    total_duration_seconds: float = 0.0
    error: Optional[str] = None
    success: bool = False


class DebateEngine:
    """
    Orchestrates the complete Multi-Agent Debate System pipeline.

    Usage:
        engine = DebateEngine()
        result = engine.run("AAPL")
        print(result.final_decision.investment_signal)
    """

    def __init__(self) -> None:
        self.market_service = MarketDataService()
        self.fundamentals_service = FundamentalsService()
        self.news_service = NewsService()
        self.sentiment_service = SentimentService()
        self.indicator_calc = TechnicalIndicators()
        self.signal_gen = SignalGenerator()
        logger.info("DebateEngine initialised | model={}", settings.default_llm_model)

    def run(
        self,
        ticker: str,
        model: str = None,
        rounds: int = None,
    ) -> DebateResult:
        """
        Run the complete debate pipeline for a stock ticker.

        Args:
            ticker: Stock symbol (e.g., "AAPL").
            model:  Model ID for the configured provider. Defaults to settings.default_llm_model.
            rounds: Number of debate rounds. Defaults to settings.debate_rounds.

        Returns:
            DebateResult with all data and final decision.
        """
        ticker = ticker.upper().strip()
        model = model or settings.default_llm_model
        rounds = rounds or settings.debate_rounds

        result = DebateResult(ticker=ticker)
        start_time = time.time()

        logger.info("━" * 60)
        logger.info("Starting debate for {} | model={} | rounds={}", ticker, model, rounds)
        logger.info("━" * 60)

        try:
            # ── Step 1: Market Data ────────────────────────────────────────────
            logger.info("[1/6] Fetching market data...")
            market_data = self.market_service.get_market_data(ticker)
            if market_data.error:
                raise ValueError(f"Market data error: {market_data.error}")

            # ── Step 2: Fundamentals ───────────────────────────────────────────
            logger.info("[2/6] Fetching fundamentals...")
            fundamentals = self.fundamentals_service.get_fundamentals(ticker)
            fund_dict = fundamentals.to_summary_dict()

            # ── Step 3: Technical Indicators ───────────────────────────────────
            logger.info("[3/6] Calculating technical indicators...")
            indicator_result = self.indicator_calc.calculate(market_data.ohlcv, ticker)
            indicator_dict = indicator_result.to_llm_context()

            signals = self.signal_gen.generate(indicator_result)
            tech_score, tech_overall = self.signal_gen.aggregate_score(signals)
            signal_dicts = [dataclasses.asdict(s) for s in signals]

            # ── Step 4: News ───────────────────────────────────────────────────
            logger.info("[4/6] Fetching news...")
            news_articles = self.news_service.get_news(
                ticker=ticker,
                company_name=market_data.company_name,
            )

            # ── Step 5: Sentiment ──────────────────────────────────────────────
            logger.info("[5/6] Analysing sentiment...")
            sentiment_result = self.sentiment_service.analyse_articles(news_articles, ticker)
            sent_dict = dataclasses.asdict(sentiment_result)

            # ── Build market_context for LLM prompts ───────────────────────────
            news_headlines = [a.title for a in news_articles[:8]]
            news_dicts = [dataclasses.asdict(a) for a in news_articles]

            market_context: Dict[str, Any] = {
                "ticker": ticker,
                "company_name": market_data.company_name,
                "current_price": market_data.current_price,
                "previous_close": market_data.previous_close,
                "price_change_pct": market_data.price_change_pct,
                "market_cap": market_data.market_cap,
                "sector": market_data.sector,
                "industry": market_data.industry,
                "description": market_data.description[:800],
                "volume": market_data.volume,
                "avg_volume": market_data.avg_volume,
                "week_52_high": market_data.week_52_high,
                "week_52_low": market_data.week_52_low,
                "indicators": indicator_dict,
                "technical_score": tech_score,
                "technical_overall": tech_overall,
                "fundamentals": fund_dict,
                "sentiment": sent_dict,
                "news_headlines": news_headlines,
            }

            # ── Step 6: Run Debate ─────────────────────────────────────────────
            logger.info("[6/6] Running LangGraph debate ({} rounds)...", rounds)
            debate_graph = build_debate_graph(rounds)

            initial_state: DebateState = {
                "ticker": ticker,
                "model_name": model,
                "debate_rounds": rounds,
                "current_round": 0,
                "market_context": market_context,
                "current_price": market_data.current_price,
                "price_change_pct": market_data.price_change_pct,
                "market_cap": market_data.market_cap,
                "sector": market_data.sector,
                "industry": market_data.industry,
                "company_name": market_data.company_name,
                "description": market_data.description,
                "indicators": indicator_dict,
                "indicator_signals": signal_dicts,
                "technical_score": tech_score,
                "technical_overall": tech_overall,
                "fundamentals": fund_dict,
                "news_headlines": news_headlines,
                "news_articles": news_dicts,
                "sentiment": sent_dict,
                "bull_responses": [],
                "bear_responses": [],
                "neutral_responses": [],
                "debate_history": [],
                "full_transcript": [],
                "final_decision": {},
                "started_at": result.started_at,
                "completed_at": "",
                "total_latency_ms": 0.0,
                "error": None,
                "status": "running",
            }

            final_state = debate_graph.invoke(initial_state)

            # ── Assemble Result ────────────────────────────────────────────────
            final_decision_dict = final_state.get("final_decision", {})

            # Re-hydrate FinalDecision dataclass
            fd_fields = {f.name for f in dataclasses.fields(FinalDecision)}
            final_decision = FinalDecision(
                **{k: v for k, v in final_decision_dict.items() if k in fd_fields}
            )

            total_duration = time.time() - start_time
            result.final_decision = final_decision
            result.market_data = {
                "ticker": ticker,
                "company_name": market_data.company_name,
                "current_price": market_data.current_price,
                "price_change": market_data.price_change,
                "price_change_pct": market_data.price_change_pct,
                "previous_close": market_data.previous_close,
                "open_price": market_data.open_price,
                "day_high": market_data.day_high,
                "day_low": market_data.day_low,
                "week_52_high": market_data.week_52_high,
                "week_52_low": market_data.week_52_low,
                "volume": market_data.volume,
                "avg_volume": market_data.avg_volume,
                "market_cap": market_data.market_cap,
                "sector": market_data.sector,
                "industry": market_data.industry,
                "exchange": market_data.exchange,
                "currency": market_data.currency,
                "description": market_data.description,
                "website": market_data.website,
            }
            result.indicators = indicator_dict
            result.indicator_signals = signal_dicts
            result.fundamentals = fund_dict
            result.news_articles = news_dicts
            result.sentiment = sent_dict
            result.full_transcript = final_state.get("full_transcript", [])
            result.debate_history = final_state.get("debate_history", [])
            result.technical_score = tech_score
            result.technical_overall = tech_overall
            result.completed_at = utc_now_str()
            result.total_duration_seconds = round(total_duration, 2)
            result.success = True

            logger.info("━" * 60)
            logger.info(
                "✓ Debate complete | {} | Signal={} | Score={:.1f} | Duration={:.1f}s",
                ticker,
                final_decision.investment_signal,
                final_decision.overall_score,
                total_duration,
            )
            logger.info("━" * 60)

        except Exception as exc:
            logger.error("DebateEngine failed for {}: {}", ticker, exc, exc_info=True)
            result.error = str(exc)
            result.success = False
            result.completed_at = utc_now_str()
            result.total_duration_seconds = round(time.time() - start_time, 2)

        return result
