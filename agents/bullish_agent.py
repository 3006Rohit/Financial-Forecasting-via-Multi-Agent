"""
agents/bullish_agent.py
==============================================================================
Bullish Agent — Persona: Long-term investor / Growth bull

Seeks every positive catalyst for buying the stock:
  - Strong fundamentals (revenue growth, margins, FCF)
  - Bullish technical signals
  - Positive sentiment / news
  - Valuation opportunities
  - Competitive moat
==============================================================================
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from agents.base_agent import BaseAgent, AgentResponse
from utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class BullishResponse(AgentResponse):
    """Extended response with bullish-specific fields."""
    bullish_score: float = 50.0
    key_catalysts: List[str] = None
    price_target_rationale: str = ""

    def __post_init__(self):
        if self.key_catalysts is None:
            self.key_catalysts = []


class BullishAgent(BaseAgent):
    """
    Acts as an aggressive long-term growth investor.
    Finds every reason why the stock should be bought.
    """

    @property
    def name(self) -> str:
        return "Bullish Agent"

    @property
    def persona(self) -> str:
        return (
            "You are a top-performing long-term growth investor with 25 years of experience, "
            "similar to Peter Lynch and Warren Buffett. You are EXTREMELY optimistic about stocks "
            "with strong fundamentals, innovation, and market leadership. You look for hidden gems "
            "and undervalued opportunities. You always find compelling reasons to BUY."
        )

    @property
    def required_keys(self) -> List[str]:
        return ["reasoning", "confidence", "bullish_score", "summary", "key_catalysts"]

    def build_prompt(
        self,
        market_context: Dict[str, Any],
        debate_history: List[str],
        round_number: int,
    ) -> str:
        """Build the bullish agent prompt for the given round."""
        context_str = self._format_market_context(market_context)
        history_str = self._format_debate_history(debate_history)
        ticker = market_context.get("ticker", "this stock")

        if round_number == 1:
            task = f"""
TASK — ROUND 1 (Initial Position):
You are presenting your BULLISH case for {ticker}.

Analyse the data above and find EVERY compelling reason to BUY this stock:
1. Strong revenue/earnings growth potential
2. Attractive valuation relative to peers
3. Bullish technical chart patterns
4. Positive market sentiment and news
5. Competitive advantages and moat
6. Industry tailwinds
7. Management quality and capital allocation
8. Upcoming catalysts (earnings, products, partnerships)

Be aggressive and thorough. Present a strong bull case.
"""
        elif round_number == 2:
            task = f"""
TASK — ROUND 2 (Rebuttal):
The Bearish Agent has challenged your bull case. Review the debate history and REINFORCE your bull thesis.

Previous Debate:
{history_str}

Address the bearish concerns but DEFEND your bull case:
- Counter each bearish argument with data
- Highlight what the bears are missing or overweighting
- Provide additional bullish evidence
- Explain why the risks are manageable
"""
        else:  # Round 3
            task = f"""
TASK — ROUND 3 (Final Conclusion):
Provide your FINAL and DEFINITIVE bullish verdict for {ticker}.

Previous Debate:
{history_str}

Synthesise all arguments and provide:
- Your strongest bull case (top 3 reasons)
- Final confidence level
- Final bullish score (0–100, where 100 = extremely bullish)
- One-paragraph investor summary
"""

        json_inst = self._json_instruction(self.required_keys + ["price_target_rationale"])

        return f"""
{self.persona}

{context_str}

{task}

{json_inst}

Respond with ONLY valid JSON:
{{
  "reasoning": "Detailed bullish reasoning (minimum 200 words)...",
  "confidence": 80,
  "bullish_score": 75,
  "summary": "Brief bull case summary for investors...",
  "key_catalysts": ["Catalyst 1", "Catalyst 2", "Catalyst 3"],
  "price_target_rationale": "Why the stock should go higher..."
}}
"""

    def _build_response(self, parsed: dict, raw: str, round_number: int, latency_ms: float) -> BullishResponse:
        """Build BullishResponse from parsed JSON dict."""
        return BullishResponse(
            agent_name=self.name,
            reasoning=str(parsed.get("reasoning", "")),
            summary=str(parsed.get("summary", "")),
            confidence=float(parsed.get("confidence", 50.0)),
            score=float(parsed.get("bullish_score", 50.0)),
            bullish_score=float(parsed.get("bullish_score", 50.0)),
            key_catalysts=parsed.get("key_catalysts", []),
            price_target_rationale=str(parsed.get("price_target_rationale", "")),
            raw_response=raw,
            round_number=round_number,
            latency_ms=round(latency_ms, 1),
        )
