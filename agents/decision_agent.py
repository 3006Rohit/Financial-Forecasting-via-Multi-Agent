"""
agents/decision_agent.py
==============================================================================
Decision Agent — Final weighted aggregation of all three agents' outputs.

Weighting:
  Bullish Agent: 40%
  Bearish Agent: 40%
  Neutral Agent: 20%

The bearish score is inverted (bearish_score = 100 means very bearish → low final score).
Produces a final investment signal: STRONG BUY / BUY / HOLD / SELL / STRONG SELL
==============================================================================
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from agents.base_agent import AgentResponse
from agents.bullish_agent import BullishResponse
from agents.bearish_agent import BearishResponse
from agents.neutral_agent import NeutralResponse
from config.config import settings
from utils.helpers import score_to_signal, risk_to_label, utc_now_str
from utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class FinalDecision:
    """
    Complete investment decision produced by the Decision Agent.
    This is the top-level output of the entire debate pipeline.
    """
    ticker: str

    # ── Scores ────────────────────────────────────────────────────────────────
    overall_score: float = 50.0         # Weighted composite (0–100)
    bull_score: float = 50.0
    bear_score: float = 50.0
    neutral_score: float = 50.0
    risk_score: float = 50.0

    # ── Probabilities ─────────────────────────────────────────────────────────
    buy_probability: float = 0.5        # 0–1
    sell_probability: float = 0.5       # 0–1
    hold_probability: float = 0.0       # 0–1

    # ── Confidence & Risk ─────────────────────────────────────────────────────
    overall_confidence: float = 50.0    # 0–100
    risk_level: str = "MEDIUM"
    risk_label: str = "MEDIUM"

    # ── Investment Signal ─────────────────────────────────────────────────────
    investment_signal: str = "HOLD"     # STRONG BUY / BUY / HOLD / SELL / STRONG SELL
    trend_direction: str = "NEUTRAL"    # BULLISH / BEARISH / NEUTRAL
    signal_color: str = "#FFC107"

    # ── Explanations ──────────────────────────────────────────────────────────
    short_explanation: str = ""
    long_explanation: str = ""

    # ── Agent Contributions ───────────────────────────────────────────────────
    bull_reasoning: str = ""
    bear_reasoning: str = ""
    neutral_reasoning: str = ""
    bull_confidence: float = 50.0
    bear_confidence: float = 50.0
    neutral_confidence: float = 50.0

    # ── Catalysts / Risks ────────────────────────────────────────────────────
    key_catalysts: List[str] = field(default_factory=list)
    key_risks: List[str] = field(default_factory=list)
    key_uncertainties: List[str] = field(default_factory=list)

    # ── Debate Metadata ───────────────────────────────────────────────────────
    debate_rounds_completed: int = 0
    total_latency_ms: float = 0.0
    generated_at: str = field(default_factory=utc_now_str)


class DecisionAgent:
    """
    Aggregates all agent outputs into a final investment decision.

    Uses weighted scoring:
      - Bull score contributes positively (weighted 40%)
      - Bear score is inverted and contributes as risk discount (weighted 40%)
      - Neutral score acts as anchor / tiebreaker (weighted 20%)
    """

    def __init__(self) -> None:
        self.bull_weight = settings.bull_weight
        self.bear_weight = settings.bear_weight
        self.neutral_weight = settings.neutral_weight
        logger.info(
            "DecisionAgent initialised | weights: bull={:.0%} bear={:.0%} neutral={:.0%}",
            self.bull_weight,
            self.bear_weight,
            self.neutral_weight,
        )

    def decide(
        self,
        ticker: str,
        bull_responses: List[BullishResponse],
        bear_responses: List[BearishResponse],
        neutral_responses: List[NeutralResponse],
    ) -> FinalDecision:
        """
        Generate a final investment decision from all agent responses.

        Args:
            ticker:           Stock symbol.
            bull_responses:   All bullish agent responses (one per round).
            bear_responses:   All bearish agent responses (one per round).
            neutral_responses: All neutral agent responses (one per round).

        Returns:
            FinalDecision with complete investment recommendation.
        """
        logger.info(
            "Decision Agent computing final recommendation for {} | rounds={}",
            ticker,
            len(bull_responses),
        )

        # ── Extract final round responses ─────────────────────────────────────
        bull_final = bull_responses[-1] if bull_responses else None
        bear_final = bear_responses[-1] if bear_responses else None
        neutral_final = neutral_responses[-1] if neutral_responses else None

        # ── Raw scores ────────────────────────────────────────────────────────
        bull_score = bull_final.bullish_score if bull_final else 50.0
        bear_score = bear_final.bearish_score if bear_final else 50.0
        neutral_score = neutral_final.neutral_score if neutral_final else 50.0
        risk_score = neutral_final.risk_score if neutral_final else 50.0

        # ── Weighted composite ────────────────────────────────────────────────
        # Bearish score is inverted: high bearish → low contribution to overall
        bear_contribution = 100.0 - bear_score  # e.g., bear=75 → 25 (negative outlook)

        overall_score = (
            bull_score * self.bull_weight
            + bear_contribution * self.bear_weight
            + neutral_score * self.neutral_weight
        )
        overall_score = max(0.0, min(100.0, overall_score))

        # ── Signal mapping ─────────────────────────────────────────────────────
        investment_signal = score_to_signal(overall_score)
        risk_label = neutral_final.risk_level if neutral_final else risk_to_label(risk_score)

        # ── Probabilities ─────────────────────────────────────────────────────
        # Normalise to three outcomes: buy, hold, sell
        buy_prob = overall_score / 100.0
        sell_prob = (100.0 - overall_score) / 100.0
        hold_prob = 1.0 - abs(buy_prob - sell_prob)  # Uncertainty component
        # Re-normalise to sum to 1
        total_p = buy_prob + sell_prob + hold_prob
        buy_prob /= total_p
        sell_prob /= total_p
        hold_prob /= total_p

        # ── Confidence ────────────────────────────────────────────────────────
        bull_conf = bull_final.confidence if bull_final else 50.0
        bear_conf = bear_final.confidence if bear_final else 50.0
        neutral_conf = neutral_final.confidence if neutral_final else 50.0
        overall_conf = (
            bull_conf * self.bull_weight
            + bear_conf * self.bear_weight
            + neutral_conf * self.neutral_weight
        )

        # ── Trend ─────────────────────────────────────────────────────────────
        trend = (
            "BULLISH" if overall_score >= 60
            else "BEARISH" if overall_score <= 40
            else "NEUTRAL"
        )

        # ── Signal colour ─────────────────────────────────────────────────────
        from utils.helpers import signal_to_color
        signal_color = signal_to_color(investment_signal)

        # ── Collect catalysts / risks ─────────────────────────────────────────
        key_catalysts = (bull_final.key_catalysts if bull_final and hasattr(bull_final, 'key_catalysts') else []) or []
        key_risks = (bear_final.key_risks if bear_final and hasattr(bear_final, 'key_risks') else []) or []
        key_uncertainties = (neutral_final.key_uncertainties if neutral_final and hasattr(neutral_final, 'key_uncertainties') else []) or []

        # ── Explanations ──────────────────────────────────────────────────────
        short_explanation = self._build_short_explanation(
            ticker, investment_signal, overall_score, bull_score, bear_score, neutral_score
        )
        long_explanation = self._build_long_explanation(
            ticker, investment_signal, overall_score, overall_conf,
            bull_final, bear_final, neutral_final
        )

        # ── Total latency ─────────────────────────────────────────────────────
        total_latency = sum(
            (r.latency_ms for r in bull_responses + bear_responses + neutral_responses), 0.0
        )

        decision = FinalDecision(
            ticker=ticker,
            overall_score=round(overall_score, 2),
            bull_score=round(bull_score, 2),
            bear_score=round(bear_score, 2),
            neutral_score=round(neutral_score, 2),
            risk_score=round(risk_score, 2),
            buy_probability=round(buy_prob, 4),
            sell_probability=round(sell_prob, 4),
            hold_probability=round(hold_prob, 4),
            overall_confidence=round(overall_conf, 2),
            risk_level=str(risk_score),
            risk_label=risk_label,
            investment_signal=investment_signal,
            trend_direction=trend,
            signal_color=signal_color,
            short_explanation=short_explanation,
            long_explanation=long_explanation,
            bull_reasoning=bull_final.reasoning if bull_final else "",
            bear_reasoning=bear_final.reasoning if bear_final else "",
            neutral_reasoning=neutral_final.reasoning if neutral_final else "",
            bull_confidence=round(bull_conf, 2),
            bear_confidence=round(bear_conf, 2),
            neutral_confidence=round(neutral_conf, 2),
            key_catalysts=key_catalysts[:5],
            key_risks=key_risks[:5],
            key_uncertainties=key_uncertainties[:5],
            debate_rounds_completed=len(bull_responses),
            total_latency_ms=round(total_latency, 1),
        )

        logger.info(
            "✓ Final Decision for {} | Signal={} | Score={:.1f} | Risk={}",
            ticker,
            investment_signal,
            overall_score,
            risk_label,
        )
        return decision

    # ── Explanation Builders ──────────────────────────────────────────────────

    @staticmethod
    def _build_short_explanation(
        ticker: str,
        signal: str,
        score: float,
        bull: float,
        bear: float,
        neutral: float,
    ) -> str:
        """Generate a one-line explanation of the decision."""
        dominant = "bulls" if bull > bear else "bears"
        return (
            f"{ticker} receives a {signal} signal (score: {score:.1f}/100). "
            f"The {dominant} dominate with bull={bull:.0f}, bear={bear:.0f}, neutral={neutral:.0f}."
        )

    @staticmethod
    def _build_long_explanation(
        ticker: str,
        signal: str,
        score: float,
        confidence: float,
        bull: Optional[BullishResponse],
        bear: Optional[BearishResponse],
        neutral: Optional[NeutralResponse],
    ) -> str:
        """Generate a paragraph-length explanation combining all agent summaries."""
        bull_summary = bull.summary if bull else "No bullish analysis available."
        bear_summary = bear.summary if bear else "No bearish analysis available."
        neutral_summary = neutral.summary if neutral else "No neutral analysis available."

        return (
            f"Investment Signal: {signal} | Composite Score: {score:.1f}/100 | "
            f"Confidence: {confidence:.1f}%\n\n"
            f"Bull Case: {bull_summary}\n\n"
            f"Bear Case: {bear_summary}\n\n"
            f"Institutional View: {neutral_summary}"
        )
