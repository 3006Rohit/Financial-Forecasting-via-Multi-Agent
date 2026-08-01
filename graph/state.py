"""
graph/state.py
==============================================================================
LangGraph StateGraph state definition for the Multi-Agent Debate System.

DebateState is a TypedDict that carries all information through the graph:
  - Market data, indicators, fundamentals, sentiment
  - Agent responses per round
  - Debate transcript history
  - Final decision
==============================================================================
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, TypedDict


class DebateState(TypedDict, total=False):
    """
    Complete state passed between LangGraph nodes.

    All fields are optional (total=False) so that nodes can update
    only their specific slice of state.
    """

    # ── Input ─────────────────────────────────────────────────────────────────
    ticker: str
    model_name: str
    debate_rounds: int
    current_round: int

    # ── Market Context (passed to all agents) ─────────────────────────────────
    market_context: Dict[str, Any]      # Combined dict for LLM prompts
    current_price: float
    price_change_pct: float
    market_cap: float
    sector: str
    industry: str
    company_name: str
    description: str

    # ── Technical Indicators ─────────────────────────────────────────────────
    indicators: Dict[str, Any]          # to_llm_context() dict
    indicator_signals: List[Dict]       # List of signal dicts
    technical_score: float              # 0–100
    technical_overall: str              # BULLISH/BEARISH/NEUTRAL

    # ── Fundamentals ─────────────────────────────────────────────────────────
    fundamentals: Dict[str, Any]        # to_summary_dict() dict

    # ── News & Sentiment ──────────────────────────────────────────────────────
    news_headlines: List[str]           # List of headline strings
    news_articles: List[Dict]           # Full article dicts for UI
    sentiment: Dict[str, Any]           # SentimentResult fields

    # ── Agent Responses (accumulated per round) ───────────────────────────────
    bull_responses: List[Dict]          # BullishResponse dicts per round
    bear_responses: List[Dict]          # BearishResponse dicts per round
    neutral_responses: List[Dict]       # NeutralResponse dicts per round

    # ── Debate Transcript ─────────────────────────────────────────────────────
    debate_history: List[str]           # Human-readable round summaries
    full_transcript: List[Dict]         # Structured round-by-round transcript

    # ── Final Decision ────────────────────────────────────────────────────────
    final_decision: Dict[str, Any]      # FinalDecision as dict

    # ── Metadata ──────────────────────────────────────────────────────────────
    started_at: str
    completed_at: str
    total_latency_ms: float
    error: Optional[str]
    status: str                         # "running" / "completed" / "error"
