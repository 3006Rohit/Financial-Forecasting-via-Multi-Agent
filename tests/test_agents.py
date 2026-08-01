"""
tests/test_agents.py
==============================================================================
Unit tests for AI agents (using mocked LLM responses).
==============================================================================
"""

import json
import pytest
from unittest.mock import patch, MagicMock

from agents.base_agent import BaseAgent, AgentResponse
from agents.bullish_agent import BullishAgent, BullishResponse
from agents.bearish_agent import BearishAgent, BearishResponse
from agents.neutral_agent import NeutralAgent, NeutralResponse
from agents.decision_agent import DecisionAgent, FinalDecision
from utils.helpers import extract_json_from_text, validate_agent_response


# ── Fixtures ──────────────────────────────────────────────────────────────────

SAMPLE_MARKET_CONTEXT = {
    "ticker": "AAPL",
    "company_name": "Apple Inc.",
    "current_price": 185.50,
    "price_change_pct": 1.23,
    "market_cap": 2_900_000_000_000,
    "sector": "Technology",
    "industry": "Consumer Electronics",
    "description": "Apple designs and sells consumer electronics.",
    "indicators": {"RSI": 55.0, "MACD": 0.5, "EMA_20": 180.0},
    "fundamentals": {"pe_ratio": 28.5, "revenue_ttm": 383e9, "roe_pct": 150.0},
    "sentiment": {"overall_sentiment": "POSITIVE", "overall_score": 0.3},
    "news_headlines": ["Apple beats earnings estimates", "iPhone 16 demand strong"],
}

BULLISH_JSON = {
    "reasoning": "Apple has strong fundamentals with excellent margins.",
    "confidence": 80,
    "bullish_score": 75,
    "summary": "Apple is a strong buy on earnings momentum.",
    "key_catalysts": ["AI integration", "Strong iPhone cycle"],
    "price_target_rationale": "Target $220 based on 30x forward PE.",
}

BEARISH_JSON = {
    "reasoning": "Apple faces high valuation risks and China headwinds.",
    "confidence": 70,
    "bearish_score": 65,
    "summary": "Valuation is stretched at current levels.",
    "key_risks": ["China sales slowdown", "High PE ratio"],
    "downside_rationale": "Could fall to $160 on margin compression.",
}

NEUTRAL_JSON = {
    "reasoning": "Both bull and bear cases have merit. Balanced view.",
    "confidence": 65,
    "neutral_score": 52,
    "risk_score": 45,
    "risk_level": "MEDIUM",
    "summary": "Hold with slight bullish bias.",
    "bull_points_valid": ["Strong FCF"],
    "bear_points_valid": ["High PE"],
    "key_uncertainties": ["China regulatory risk"],
}


# ── JSON Extraction Tests ─────────────────────────────────────────────────────

class TestJsonExtraction:
    
    def test_direct_json_parse(self):
        text = json.dumps({"reasoning": "test", "score": 75})
        result = extract_json_from_text(text)
        assert result is not None
        assert result["score"] == 75

    def test_json_in_code_block(self):
        text = '```json\n{"reasoning": "test", "score": 75}\n```'
        result = extract_json_from_text(text)
        assert result is not None
        assert result["score"] == 75

    def test_json_with_surrounding_text(self):
        text = 'Here is my analysis:\n{"reasoning": "good", "score": 60}\n\nEnd.'
        result = extract_json_from_text(text)
        assert result is not None

    def test_invalid_json_returns_none(self):
        result = extract_json_from_text("This is not JSON at all.")
        assert result is None

    def test_validate_response_passes(self):
        data = {"reasoning": "x", "confidence": 80, "score": 70}
        assert validate_agent_response(data, ["reasoning", "confidence", "score"])

    def test_validate_response_fails_missing_keys(self):
        data = {"reasoning": "x"}
        assert not validate_agent_response(data, ["reasoning", "confidence", "score"])


# ── Agent Response Building Tests ─────────────────────────────────────────────

class TestBullishAgent:

    @patch("agents.base_agent.BaseAgent._call_ollama")
    def test_call_returns_bullish_response(self, mock_ollama):
        mock_ollama.return_value = json.dumps(BULLISH_JSON)
        agent = BullishAgent()
        response = agent.call(SAMPLE_MARKET_CONTEXT, [], round_number=1)
        assert isinstance(response, BullishResponse)
        assert response.bullish_score == 75
        assert response.confidence == 80

    @patch("agents.base_agent.BaseAgent._call_ollama")
    def test_key_catalysts_populated(self, mock_ollama):
        mock_ollama.return_value = json.dumps(BULLISH_JSON)
        agent = BullishAgent()
        response = agent.call(SAMPLE_MARKET_CONTEXT, [], round_number=1)
        assert len(response.key_catalysts) == 2

    @patch("agents.base_agent.BaseAgent._call_ollama")
    def test_fallback_on_invalid_json(self, mock_ollama):
        mock_ollama.return_value = "I cannot answer in JSON format."
        agent = BullishAgent()
        response = agent.call(SAMPLE_MARKET_CONTEXT, [], round_number=1)
        assert response.error is not None


class TestBearishAgent:

    @patch("agents.base_agent.BaseAgent._call_ollama")
    def test_call_returns_bearish_response(self, mock_ollama):
        mock_ollama.return_value = json.dumps(BEARISH_JSON)
        agent = BearishAgent()
        response = agent.call(SAMPLE_MARKET_CONTEXT, [], round_number=1)
        assert isinstance(response, BearishResponse)
        assert response.bearish_score == 65

    @patch("agents.base_agent.BaseAgent._call_ollama")
    def test_key_risks_populated(self, mock_ollama):
        mock_ollama.return_value = json.dumps(BEARISH_JSON)
        agent = BearishAgent()
        response = agent.call(SAMPLE_MARKET_CONTEXT, [], round_number=1)
        assert len(response.key_risks) == 2


class TestNeutralAgent:

    @patch("agents.base_agent.BaseAgent._call_ollama")
    def test_call_returns_neutral_response(self, mock_ollama):
        mock_ollama.return_value = json.dumps(NEUTRAL_JSON)
        agent = NeutralAgent()
        response = agent.call(SAMPLE_MARKET_CONTEXT, [], round_number=1)
        assert isinstance(response, NeutralResponse)
        assert response.neutral_score == 52
        assert response.risk_score == 45
        assert response.risk_level == "MEDIUM"


# ── Decision Agent Tests ───────────────────────────────────────────────────────

class TestDecisionAgent:

    def _make_bull(self, score=75, conf=80):
        from agents.bullish_agent import BullishResponse
        return BullishResponse(agent_name="Bullish Agent", reasoning="", summary="",
                                confidence=conf, score=score, bullish_score=score,
                                key_catalysts=["Cat1"], round_number=3)

    def _make_bear(self, score=65, conf=70):
        from agents.bearish_agent import BearishResponse
        return BearishResponse(agent_name="Bearish Agent", reasoning="", summary="",
                                confidence=conf, score=score, bearish_score=score,
                                key_risks=["Risk1"], round_number=3)

    def _make_neutral(self, neutral_score=52, risk_score=45, conf=65):
        from agents.neutral_agent import NeutralResponse
        return NeutralResponse(agent_name="Neutral Agent", reasoning="", summary="",
                                confidence=conf, score=neutral_score, neutral_score=neutral_score,
                                risk_score=risk_score, risk_level="MEDIUM", round_number=3)

    def test_decide_returns_final_decision(self):
        agent = DecisionAgent()
        decision = agent.decide(
            ticker="AAPL",
            bull_responses=[self._make_bull()],
            bear_responses=[self._make_bear()],
            neutral_responses=[self._make_neutral()],
        )
        assert isinstance(decision, FinalDecision)

    def test_overall_score_in_range(self):
        agent = DecisionAgent()
        decision = agent.decide(
            "AAPL",
            [self._make_bull(75)],
            [self._make_bear(65)],
            [self._make_neutral(52)],
        )
        assert 0.0 <= decision.overall_score <= 100.0

    def test_probabilities_sum_to_one(self):
        agent = DecisionAgent()
        decision = agent.decide(
            "AAPL",
            [self._make_bull(60)],
            [self._make_bear(50)],
            [self._make_neutral(55)],
        )
        total = decision.buy_probability + decision.sell_probability + decision.hold_probability
        assert abs(total - 1.0) < 0.01

    def test_very_bullish_gives_buy_signal(self):
        agent = DecisionAgent()
        decision = agent.decide(
            "AAPL",
            [self._make_bull(95)],
            [self._make_bear(20)],
            [self._make_neutral(80)],
        )
        assert decision.investment_signal in ("BUY", "STRONG BUY")

    def test_very_bearish_gives_sell_signal(self):
        agent = DecisionAgent()
        decision = agent.decide(
            "AAPL",
            [self._make_bull(15)],
            [self._make_bear(90)],
            [self._make_neutral(20)],
        )
        assert decision.investment_signal in ("SELL", "STRONG SELL")
