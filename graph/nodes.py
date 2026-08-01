"""
graph/nodes.py
==============================================================================
LangGraph node functions.

Each node function receives the DebateState and returns a partial state update.
Nodes are pure functions that do NOT mutate state directly.
==============================================================================
"""

from __future__ import annotations

import dataclasses
from datetime import datetime, timezone
from typing import Any, Dict, List

from agents.bullish_agent import BullishAgent
from agents.bearish_agent import BearishAgent
from agents.neutral_agent import NeutralAgent
from agents.decision_agent import DecisionAgent, FinalDecision
from agents.bullish_agent import BullishResponse
from agents.bearish_agent import BearishResponse
from agents.neutral_agent import NeutralResponse
from graph.state import DebateState
from utils.helpers import utc_now_str
from utils.logger import get_logger

logger = get_logger(__name__)


def _response_to_dict(response) -> Dict[str, Any]:
    """Convert a dataclass agent response to a plain dict."""
    if dataclasses.is_dataclass(response):
        return dataclasses.asdict(response)
    return dict(response)


def _build_round_summary(
    round_num: int,
    bull: Dict,
    bear: Dict,
    neutral: Dict,
) -> str:
    """Create a human-readable summary of one debate round."""
    return (
        f"=== ROUND {round_num} ===\n"
        f"[Bullish Agent] Score={bull.get('bullish_score', bull.get('score', 50)):.1f} | "
        f"Confidence={bull.get('confidence', 50):.1f}%\n"
        f"Summary: {bull.get('summary', '')}\n\n"
        f"[Bearish Agent] Score={bear.get('bearish_score', bear.get('score', 50)):.1f} | "
        f"Confidence={bear.get('confidence', 50):.1f}%\n"
        f"Summary: {bear.get('summary', '')}\n\n"
        f"[Neutral Agent] Neutral={neutral.get('neutral_score', 50):.1f} | "
        f"Risk={neutral.get('risk_score', 50):.1f} | "
        f"Confidence={neutral.get('confidence', 50):.1f}%\n"
        f"Summary: {neutral.get('summary', '')}\n"
    )


# ══════════════════════════════════════════════════════════════════════════════
# Round Nodes
# ══════════════════════════════════════════════════════════════════════════════

def node_round_1(state: DebateState) -> Dict[str, Any]:
    """
    Round 1 — Initial positions.
    Bull explains why to buy.
    Bear explains why to avoid.
    Neutral gives initial assessment.
    """
    logger.info("Debate Round 1 starting for {}", state.get("ticker"))
    model = state.get("model_name", "llama3.2:3b")

    bull_agent = BullishAgent(model=model)
    bear_agent = BearishAgent(model=model)
    neutral_agent = NeutralAgent(model=model)

    ctx = state.get("market_context", {})
    history: List[str] = []

    # All three agents reason independently (same context, no debate history yet)
    logger.info("[Round 1] Calling Bullish Agent...")
    bull_r = bull_agent.call(ctx, history, round_number=1)

    logger.info("[Round 1] Calling Bearish Agent...")
    bear_r = bear_agent.call(ctx, history, round_number=1)

    logger.info("[Round 1] Calling Neutral Agent...")
    neutral_r = neutral_agent.call(ctx, history, round_number=1)

    bull_dict = _response_to_dict(bull_r)
    bear_dict = _response_to_dict(bear_r)
    neutral_dict = _response_to_dict(neutral_r)

    round_summary = _build_round_summary(1, bull_dict, bear_dict, neutral_dict)
    logger.info("Round 1 complete for {}", state.get("ticker"))

    return {
        "bull_responses": [bull_dict],
        "bear_responses": [bear_dict],
        "neutral_responses": [neutral_dict],
        "debate_history": [round_summary],
        "full_transcript": [{
            "round": 1,
            "bull": bull_dict,
            "bear": bear_dict,
            "neutral": neutral_dict,
        }],
        "current_round": 1,
    }


def node_round_2(state: DebateState) -> Dict[str, Any]:
    """
    Round 2 — Rebuttals.
    Bull responds to bear's critique.
    Bear responds to bull's thesis.
    Neutral synthesises and questions both.
    """
    logger.info("Debate Round 2 starting for {}", state.get("ticker"))
    model = state.get("model_name", "llama3.2:3b")

    bull_agent = BullishAgent(model=model)
    bear_agent = BearishAgent(model=model)
    neutral_agent = NeutralAgent(model=model)

    ctx = state.get("market_context", {})
    history = state.get("debate_history", [])

    logger.info("[Round 2] Calling Bullish Agent (rebuttal)...")
    bull_r = bull_agent.call(ctx, history, round_number=2)

    logger.info("[Round 2] Calling Bearish Agent (rebuttal)...")
    bear_r = bear_agent.call(ctx, history, round_number=2)

    logger.info("[Round 2] Calling Neutral Agent (synthesis)...")
    neutral_r = neutral_agent.call(ctx, history, round_number=2)

    bull_dict = _response_to_dict(bull_r)
    bear_dict = _response_to_dict(bear_r)
    neutral_dict = _response_to_dict(neutral_r)

    round_summary = _build_round_summary(2, bull_dict, bear_dict, neutral_dict)

    return {
        "bull_responses": state.get("bull_responses", []) + [bull_dict],
        "bear_responses": state.get("bear_responses", []) + [bear_dict],
        "neutral_responses": state.get("neutral_responses", []) + [neutral_dict],
        "debate_history": history + [round_summary],
        "full_transcript": state.get("full_transcript", []) + [{
            "round": 2,
            "bull": bull_dict,
            "bear": bear_dict,
            "neutral": neutral_dict,
        }],
        "current_round": 2,
    }


def node_round_3(state: DebateState) -> Dict[str, Any]:
    """
    Round 3 — Final conclusions.
    Each agent provides their definitive verdict.
    """
    logger.info("Debate Round 3 starting for {}", state.get("ticker"))
    model = state.get("model_name", "llama3.2:3b")

    bull_agent = BullishAgent(model=model)
    bear_agent = BearishAgent(model=model)
    neutral_agent = NeutralAgent(model=model)

    ctx = state.get("market_context", {})
    history = state.get("debate_history", [])

    logger.info("[Round 3] Calling Bullish Agent (final verdict)...")
    bull_r = bull_agent.call(ctx, history, round_number=3)

    logger.info("[Round 3] Calling Bearish Agent (final verdict)...")
    bear_r = bear_agent.call(ctx, history, round_number=3)

    logger.info("[Round 3] Calling Neutral Agent (final verdict)...")
    neutral_r = neutral_agent.call(ctx, history, round_number=3)

    bull_dict = _response_to_dict(bull_r)
    bear_dict = _response_to_dict(bear_r)
    neutral_dict = _response_to_dict(neutral_r)

    round_summary = _build_round_summary(3, bull_dict, bear_dict, neutral_dict)

    return {
        "bull_responses": state.get("bull_responses", []) + [bull_dict],
        "bear_responses": state.get("bear_responses", []) + [bear_dict],
        "neutral_responses": state.get("neutral_responses", []) + [neutral_dict],
        "debate_history": history + [round_summary],
        "full_transcript": state.get("full_transcript", []) + [{
            "round": 3,
            "bull": bull_dict,
            "bear": bear_dict,
            "neutral": neutral_dict,
        }],
        "current_round": 3,
    }


# ══════════════════════════════════════════════════════════════════════════════
# Decision Node
# ══════════════════════════════════════════════════════════════════════════════

def node_decision(state: DebateState) -> Dict[str, Any]:
    """
    Decision Node — aggregates all agent responses and produces final decision.
    Uses DecisionAgent with weighted scoring.
    """
    ticker = state.get("ticker", "UNKNOWN")
    logger.info("Decision Node computing final recommendation for {}", ticker)

    # Re-hydrate typed response objects from dicts
    def to_bull(d: dict) -> BullishResponse:
        return BullishResponse(**{k: v for k, v in d.items() if k in BullishResponse.__dataclass_fields__})

    def to_bear(d: dict) -> BearishResponse:
        return BearishResponse(**{k: v for k, v in d.items() if k in BearishResponse.__dataclass_fields__})

    def to_neutral(d: dict) -> NeutralResponse:
        return NeutralResponse(**{k: v for k, v in d.items() if k in NeutralResponse.__dataclass_fields__})

    bull_responses = [to_bull(d) for d in state.get("bull_responses", [])]
    bear_responses = [to_bear(d) for d in state.get("bear_responses", [])]
    neutral_responses = [to_neutral(d) for d in state.get("neutral_responses", [])]

    decision_agent = DecisionAgent()
    final: FinalDecision = decision_agent.decide(
        ticker=ticker,
        bull_responses=bull_responses,
        bear_responses=bear_responses,
        neutral_responses=neutral_responses,
    )

    import dataclasses
    final_dict = dataclasses.asdict(final)

    return {
        "final_decision": final_dict,
        "completed_at": utc_now_str(),
        "status": "completed",
    }
