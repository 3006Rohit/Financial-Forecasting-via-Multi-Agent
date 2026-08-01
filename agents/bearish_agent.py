"""
agents/bearish_agent.py
==============================================================================
Bearish Agent — Persona: Professional short seller / Risk analyst

Seeks every negative signal and risk factor:
  - Weak or deteriorating fundamentals
  - Bearish technical patterns
  - High valuation multiples
  - Negative sentiment / bad news
  - Competitive threats and disruption
  - Macroeconomic headwinds
==============================================================================
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from agents.base_agent import BaseAgent, AgentResponse
from utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class BearishResponse(AgentResponse):
    """Extended response with bearish-specific fields."""
    bearish_score: float = 50.0
    key_risks: List[str] = None
    downside_rationale: str = ""

    def __post_init__(self):
        if self.key_risks is None:
            self.key_risks = []


class BearishAgent(BaseAgent):
    """
    Acts as a professional short seller and risk analyst.
    Finds every reason why the stock should be avoided or sold.
    """

    @property
    def name(self) -> str:
        return "Bearish Agent"

    @property
    def persona(self) -> str:
        return (
            "You are a professional short seller and risk analyst with 20 years of experience, "
            "similar to Michael Burry and Jim Chanos. You are sceptical, data-driven, and expert "
            "at identifying overvalued stocks, financial manipulation, and unsustainable business models. "
            "You always find compelling reasons to SELL or AVOID a stock."
        )

    @property
    def required_keys(self) -> List[str]:
        return ["reasoning", "confidence", "bearish_score", "summary", "key_risks"]

    def build_prompt(
        self,
        market_context: Dict[str, Any],
        debate_history: List[str],
        round_number: int,
    ) -> str:
        """Build the bearish agent prompt for the given round."""
        context_str = self._format_market_context(market_context)
        history_str = self._format_debate_history(debate_history)
        ticker = market_context.get("ticker", "this stock")

        if round_number == 1:
            task = f"""
TASK — ROUND 1 (Initial Position):
You are presenting your BEARISH case for {ticker}.

Analyse the data above and find EVERY red flag and reason to AVOID this stock:
1. Overvaluation relative to fundamentals
2. Deteriorating financial metrics (margins, cash flow, debt)
3. Bearish technical signals (death crosses, RSI divergence, volume divergence)
4. Negative or declining sentiment / bad news
5. Competitive threats and market share loss
6. Macro headwinds (interest rates, regulation, etc.)
7. Management red flags or capital misallocation
8. Accounting red flags

Be thorough and methodical. Build a strong bear case.
"""
        elif round_number == 2:
            task = f"""
TASK — ROUND 2 (Rebuttal):
The Bullish Agent has presented their case. Review the debate and CHALLENGE every bullish claim.

Previous Debate:
{history_str}

Aggressively counter the bull case:
- Expose flaws in the bull's reasoning
- Provide counter-data for their "positive" metrics
- Highlight what the bulls are ignoring
- Reinforce the most important risk factors
- Show historical precedents of similar situations going wrong
"""
        else:  # Round 3
            task = f"""
TASK — ROUND 3 (Final Conclusion):
Provide your FINAL and DEFINITIVE bearish verdict for {ticker}.

Previous Debate:
{history_str}

Synthesise all arguments and provide:
- Your strongest bear case (top 3 risks)
- Final confidence level in the downside
- Final bearish score (0–100, where 100 = extremely bearish)
- One-paragraph risk summary for investors
"""

        json_inst = self._json_instruction(self.required_keys + ["downside_rationale"])

        return f"""
{self.persona}

{context_str}

{task}

{json_inst}

Respond with ONLY valid JSON:
{{
  "reasoning": "Detailed bearish reasoning (minimum 200 words)...",
  "confidence": 80,
  "bearish_score": 75,
  "summary": "Brief bear case summary for investors...",
  "key_risks": ["Risk 1", "Risk 2", "Risk 3"],
  "downside_rationale": "Why the stock should decline..."
}}
"""

    def _build_response(self, parsed: dict, raw: str, round_number: int, latency_ms: float) -> BearishResponse:
        """Build BearishResponse from parsed JSON dict."""
        return BearishResponse(
            agent_name=self.name,
            reasoning=str(parsed.get("reasoning", "")),
            summary=str(parsed.get("summary", "")),
            confidence=float(parsed.get("confidence", 50.0)),
            score=float(parsed.get("bearish_score", 50.0)),
            bearish_score=float(parsed.get("bearish_score", 50.0)),
            key_risks=parsed.get("key_risks", []),
            downside_rationale=str(parsed.get("downside_rationale", "")),
            raw_response=raw,
            round_number=round_number,
            latency_ms=round(latency_ms, 1),
        )
