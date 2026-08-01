"""
agents/neutral_agent.py
==============================================================================
Neutral Agent — Persona: Institutional analyst / Risk manager

Objective third-party evaluation:
  - Weighs both bull and bear arguments
  - Evaluates uncertainty and risk
  - Provides risk-adjusted recommendation
  - Identifies what would make them change their view
==============================================================================
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from agents.base_agent import BaseAgent, AgentResponse
from utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class NeutralResponse(AgentResponse):
    """Extended response with neutral-specific fields."""
    neutral_score: float = 50.0
    risk_score: float = 50.0
    bull_points_valid: List[str] = None
    bear_points_valid: List[str] = None
    key_uncertainties: List[str] = None
    risk_level: str = "MEDIUM"

    def __post_init__(self):
        if self.bull_points_valid is None:
            self.bull_points_valid = []
        if self.bear_points_valid is None:
            self.bear_points_valid = []
        if self.key_uncertainties is None:
            self.key_uncertainties = []


class NeutralAgent(BaseAgent):
    """
    Acts as an objective institutional analyst.
    Weighs all arguments, evaluates risks, and provides balanced assessment.
    """

    @property
    def name(self) -> str:
        return "Neutral Agent"

    @property
    def persona(self) -> str:
        return (
            "You are a senior institutional equity analyst at a major investment bank, "
            "known for your objectivity and rigorous risk management. You neither chase "
            "momentum nor short aggressively. You evaluate all evidence without bias, "
            "identify key uncertainties, and provide risk-adjusted recommendations. "
            "Your job is to balance the bull and bear cases with clear-eyed objectivity."
        )

    @property
    def required_keys(self) -> List[str]:
        return ["reasoning", "confidence", "neutral_score", "risk_score", "summary", "risk_level"]

    def build_prompt(
        self,
        market_context: Dict[str, Any],
        debate_history: List[str],
        round_number: int,
    ) -> str:
        """Build the neutral agent prompt for the given round."""
        context_str = self._format_market_context(market_context)
        history_str = self._format_debate_history(debate_history)
        ticker = market_context.get("ticker", "this stock")

        if round_number == 1:
            task = f"""
TASK — ROUND 1 (Initial Assessment):
As the neutral institutional analyst, provide your OBJECTIVE assessment of {ticker}.

Evaluate the data WITHOUT bias:
1. Assess the quality of the business (competitive moat, management)
2. Evaluate the financial health objectively
3. Determine if current valuation is fair, cheap, or expensive vs peers
4. Identify the 3 most important RISKS
5. Identify the 3 most important OPPORTUNITIES
6. Determine the current market regime (trending, ranging, volatile)
7. Rate overall uncertainty (Low/Medium/High/Very High)
8. Ask one key question to both the bull and bear: What would make you change your view?
"""
        elif round_number == 2:
            task = f"""
TASK — ROUND 2 (Synthesis & Questioning):
You have heard the Bullish and Bearish arguments. Now synthesise and probe deeper.

Previous Debate:
{history_str}

Your task:
- Identify which bull points are VALID and supported by data
- Identify which bear points are VALID and supported by data
- Point out logical fallacies or unsupported claims from BOTH sides
- Assess which side has the stronger evidence-based argument
- Identify the 2-3 KEY uncertainties that could swing the outcome either way
- Update your risk score based on new information
"""
        else:  # Round 3
            task = f"""
TASK — ROUND 3 (Final Balanced Verdict):
Provide your FINAL objective assessment of {ticker} after hearing all arguments.

Previous Debate:
{history_str}

Final assessment requirements:
- Weigh the validity of bull vs bear arguments
- Provide a neutral_score (0-100, where 50=perfectly neutral, >50=slightly bullish, <50=slightly bearish)
- Provide a risk_score (0-100, where 100=extremely high risk)
- Assign a risk level: LOW / MEDIUM / HIGH / VERY HIGH
- Final balanced summary for an institutional investor
"""

        json_inst = self._json_instruction(self.required_keys + ["bull_points_valid", "bear_points_valid", "key_uncertainties"])

        return f"""
{self.persona}

{context_str}

{task}

{json_inst}

Respond with ONLY valid JSON:
{{
  "reasoning": "Balanced reasoning considering all evidence (minimum 200 words)...",
  "confidence": 70,
  "neutral_score": 52,
  "risk_score": 55,
  "risk_level": "MEDIUM",
  "summary": "Balanced institutional assessment...",
  "bull_points_valid": ["Valid bull point 1", "Valid bull point 2"],
  "bear_points_valid": ["Valid bear point 1", "Valid bear point 2"],
  "key_uncertainties": ["Uncertainty 1", "Uncertainty 2"]
}}
"""

    def _build_response(self, parsed: dict, raw: str, round_number: int, latency_ms: float) -> NeutralResponse:
        """Build NeutralResponse from parsed JSON dict."""
        return NeutralResponse(
            agent_name=self.name,
            reasoning=str(parsed.get("reasoning", "")),
            summary=str(parsed.get("summary", "")),
            confidence=float(parsed.get("confidence", 50.0)),
            score=float(parsed.get("neutral_score", 50.0)),
            neutral_score=float(parsed.get("neutral_score", 50.0)),
            risk_score=float(parsed.get("risk_score", 50.0)),
            bull_points_valid=parsed.get("bull_points_valid", []),
            bear_points_valid=parsed.get("bear_points_valid", []),
            key_uncertainties=parsed.get("key_uncertainties", []),
            risk_level=str(parsed.get("risk_level", "MEDIUM")),
            raw_response=raw,
            round_number=round_number,
            latency_ms=round(latency_ms, 1),
        )
