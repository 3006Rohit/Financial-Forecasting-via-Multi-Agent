"""
agents/base_agent.py
==============================================================================
Abstract base class for all AI debate agents.

Handles:
  - Ollama LLM communication via HTTP
  - Prompt template rendering
  - JSON response extraction and validation
  - Retry logic on malformed responses
  - Token/latency logging
==============================================================================
"""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

import requests

from config.config import settings
from services.gemini import generate_text
from services.openrouter import NEMOTRON_MODEL, generate_text as generate_openrouter_text
from utils.helpers import extract_json_from_text, format_currency, validate_agent_response, with_retry
from utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class AgentResponse:
    """Generic agent response container."""
    agent_name: str
    reasoning: str
    summary: str
    confidence: float       # 0–100
    score: float            # Agent-specific score (0–100)
    raw_response: str = ""
    error: Optional[str] = None
    latency_ms: float = 0.0
    round_number: int = 0


class BaseAgent(ABC):
    """
    Abstract base for all debate agents.

    Subclasses must implement:
      - name: str property (agent name)
      - persona: str property (system role description)
      - required_keys: list of keys expected in JSON response
      - build_prompt(market_context, debate_history) → str
    """

    OLLAMA_GENERATE_URL: str = ""  # Set at __init__

    def __init__(self, model: str = None) -> None:
        self.model = model or settings.default_llm_model
        self.OLLAMA_GENERATE_URL = f"{settings.ollama_base_url}/api/generate"
        logger.info("Initialised {} with model={}", self.name, self.model)

    # ── Abstract Interface ────────────────────────────────────────────────────

    @property
    @abstractmethod
    def name(self) -> str:
        """Agent display name (e.g., 'Bullish Agent')."""
        ...

    @property
    @abstractmethod
    def persona(self) -> str:
        """System persona description sent to the LLM."""
        ...

    @property
    @abstractmethod
    def required_keys(self) -> List[str]:
        """Keys that must be present in the LLM's JSON response."""
        ...

    @abstractmethod
    def build_prompt(
        self,
        market_context: Dict[str, Any],
        debate_history: List[str],
        round_number: int,
    ) -> str:
        """Build the full prompt for this agent at the given round."""
        ...

    # ── Public Call Interface ─────────────────────────────────────────────────

    def call(
        self,
        market_context: Dict[str, Any],
        debate_history: List[str] = None,
        round_number: int = 1,
        temperature: float = 0.6,
    ) -> AgentResponse:
        """
        Call the LLM and parse the structured JSON response.

        Args:
            market_context: Dict with all market data, indicators, fundamentals, news.
            debate_history: List of previous round transcripts.
            round_number:   Current debate round (1–3).
            temperature:    LLM sampling temperature (0.0 = deterministic).

        Returns:
            AgentResponse with parsed fields.
        """
        debate_history = debate_history or []
        prompt = self.build_prompt(market_context, debate_history, round_number)

        start = time.time()
        raw = self._generate(prompt, temperature)
        latency_ms = (time.time() - start) * 1000

        parsed = extract_json_from_text(raw)

        if not validate_agent_response(parsed, self.required_keys):
            logger.warning("{} returned invalid JSON or missing fields. Retrying.", self.name)
            required = ", ".join(self.required_keys)
            retry_prompt = f"{prompt}\n\nReturn exactly one JSON object with all required fields: {required}."
            raw = self._generate(retry_prompt, temperature=0.0)
            parsed = extract_json_from_text(raw)

        if not validate_agent_response(parsed, self.required_keys):
            logger.error("{} failed to return valid JSON after retry.", self.name)
            return self._fallback_response(raw, round_number, latency_ms)

        return self._build_response(parsed, raw, round_number, latency_ms)

    # ── LLM Communication ─────────────────────────────────────────────────────

    def _generate(self, prompt: str, temperature: float) -> str:
        if settings.active_llm_provider == "openrouter":
            return generate_openrouter_text(
                prompt, model=self.model, temperature=temperature,
                max_tokens=settings.ollama_num_predict, timeout=settings.ollama_timeout, json_output=True,
                json_schema=self._response_schema() if self.model == NEMOTRON_MODEL else None,
            )
        if settings.active_llm_provider == "gemini":
            return generate_text(
                prompt,
                model=self.model,
                temperature=temperature,
                max_tokens=8192,
                timeout=settings.ollama_timeout,
                json_output=True,
            )
        return self._call_ollama(prompt, temperature)

    def _response_schema(self) -> dict:
        required = self.required_keys
        properties = {}
        for key in required:
            if key == "confidence" or key.endswith("_score"):
                properties[key] = {"type": "number"}
            elif key in {"key_catalysts", "key_risks"}:
                properties[key] = {"type": "array", "items": {"type": "string"}}
            else:
                properties[key] = {"type": "string"}
        return {
            "type": "object",
            "properties": properties,
            "required": required,
            "additionalProperties": False,
        }

    @with_retry(max_attempts=3, min_wait=2.0, max_wait=15.0, exceptions=(requests.RequestException,))
    def _call_ollama(self, prompt: str, temperature: float = 0.6) -> str:
        """Send a request to the Ollama /api/generate endpoint."""
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": settings.ollama_num_predict,
                "top_p": 0.9,
            },
        }
        logger.debug("Sending prompt to Ollama | model={} | len={}", self.model, len(prompt))

        resp = requests.post(
            self.OLLAMA_GENERATE_URL,
            json=payload,
            timeout=settings.ollama_timeout,
        )
        resp.raise_for_status()
        return resp.json().get("response", "")

    # ── Response Building ─────────────────────────────────────────────────────

    def _build_response(
        self,
        parsed: Dict[str, Any],
        raw: str,
        round_number: int,
        latency_ms: float,
    ) -> AgentResponse:
        """Build AgentResponse from parsed dict. Override in subclasses for custom fields."""
        return AgentResponse(
            agent_name=self.name,
            reasoning=str(parsed.get("reasoning", "")),
            summary=str(parsed.get("summary", "")),
            confidence=float(parsed.get("confidence", 50.0)),
            score=float(parsed.get("score", 50.0)),
            raw_response=raw,
            round_number=round_number,
            latency_ms=round(latency_ms, 1),
        )

    def _fallback_response(
        self, raw: str, round_number: int, latency_ms: float
    ) -> AgentResponse:
        """Return a neutral fallback when LLM fails to return valid JSON."""
        return AgentResponse(
            agent_name=self.name,
            reasoning=raw[:500] if raw else "LLM did not respond.",
            summary="Unable to parse structured response.",
            confidence=0.0,
            score=50.0,
            raw_response=raw,
            error="JSON parsing failed",
            round_number=round_number,
            latency_ms=round(latency_ms, 1),
        )

    # ── Shared Prompt Components ──────────────────────────────────────────────

    @staticmethod
    def _format_market_context(ctx: Dict[str, Any]) -> str:
        """Format market context into a structured string for the prompt."""
        ticker = ctx.get("ticker", "UNKNOWN")
        price = ctx.get("current_price", 0.0)
        change_pct = ctx.get("price_change_pct", 0.0)
        mktcap = ctx.get("market_cap", 0.0)
        sector = ctx.get("sector", "N/A")
        industry = ctx.get("industry", "N/A")

        # Indicators summary
        ind = ctx.get("indicators", {})
        # Fundamentals summary
        fund = ctx.get("fundamentals", {})
        # Sentiment
        sent = ctx.get("sentiment", {})
        # News
        news = ctx.get("news_headlines", [])
        news_str = "\n".join(f"  • {n}" for n in news[:6])

        return f"""
══════════════════════════════════════════════
STOCK MARKET ANALYSIS CONTEXT — {ticker}
══════════════════════════════════════════════

MARKET OVERVIEW:
  Ticker: {ticker}
  Price: ${price:.2f} ({change_pct:+.2f}%)
  Market Cap: ${mktcap:,.0f}
  Sector: {sector} | Industry: {industry}

TECHNICAL INDICATORS:
  RSI: {ind.get('RSI', 'N/A')}
  MACD: {ind.get('MACD', 'N/A')} | Signal: {ind.get('MACD_Signal', 'N/A')}
  EMA-20: {ind.get('EMA_20', 'N/A')} | EMA-50: {ind.get('EMA_50', 'N/A')} | EMA-200: {ind.get('EMA_200', 'N/A')}
  ADX: {ind.get('ADX', 'N/A')} | ATR: {ind.get('ATR', 'N/A')}
  Bollinger %B: {ind.get('BB_Percent', 'N/A')} | MFI: {ind.get('MFI', 'N/A')}
  Stochastic %K: {ind.get('Stochastic_K', 'N/A')} | VWAP: {ind.get('VWAP', 'N/A')}
  CCI: {ind.get('CCI', 'N/A')} | OBV: {ind.get('OBV', 'N/A')}
  Volatility (30d): {ind.get('Volatility_30d_annualised', 'N/A')}
  Golden Cross: {ind.get('Golden_Cross', False)} | Death Cross: {ind.get('Death_Cross', False)}
  Support: ${ind.get('Support', 'N/A')} | Resistance: ${ind.get('Resistance', 'N/A')}

FUNDAMENTALS:
  PE Ratio: {fund.get('pe_ratio', 'N/A')} | PEG: {fund.get('peg_ratio', 'N/A')} | P/B: {fund.get('pb_ratio', 'N/A')}
  EPS (TTM): ${fund.get('eps_ttm', 'N/A')} | Forward EPS: ${fund.get('eps_forward', 'N/A')}
  Revenue: {format_currency(fund.get('revenue_ttm'), decimals=0)} | Revenue Growth: {fund.get('revenue_growth_yoy_pct', 'N/A')}%
  Net Income: {format_currency(fund.get('net_income'), decimals=0)}
  Profit Margin: {fund.get('profit_margin_pct', 'N/A')}% | Operating Margin: {fund.get('operating_margin_pct', 'N/A')}%
  ROE: {fund.get('roe_pct', 'N/A')}% | ROA: {fund.get('roa_pct', 'N/A')}%
  Debt/Equity: {fund.get('debt_to_equity', 'N/A')} | Current Ratio: {fund.get('current_ratio', 'N/A')}
  Free Cash Flow: {format_currency(fund.get('free_cash_flow'), decimals=0)}
  Dividend Yield: {fund.get('dividend_yield_pct', 'N/A')}%
  Beta: {fund.get('beta', 'N/A')}

MARKET SENTIMENT:
  Overall: {sent.get('overall_sentiment', 'N/A')} (Score: {sent.get('overall_score', 'N/A')})
  Positive Articles: {sent.get('positive_count', 0)} | Negative: {sent.get('negative_count', 0)} | Neutral: {sent.get('neutral_count', 0)}
  LLM Summary: {sent.get('llm_summary', 'N/A')}

RECENT NEWS HEADLINES:
{news_str}
══════════════════════════════════════════════
"""

    @staticmethod
    def _format_debate_history(history: List[str]) -> str:
        """Format debate history for inclusion in the prompt."""
        if not history:
            return "No previous debate rounds."
        return "\n\n".join(
            f"[Round {i+1}]\n{entry}" for i, entry in enumerate(history)
        )

    @staticmethod
    def _json_instruction(required_keys: List[str]) -> str:
        """Standard JSON format instruction appended to every prompt."""
        keys_str = ", ".join(f'"{k}"' for k in required_keys)
        return f"""
RESPONSE FORMAT:
You MUST respond with ONLY valid JSON. No markdown, no extra text.
Required keys: {keys_str}

All numeric scores must be between 0 and 100.
"""
