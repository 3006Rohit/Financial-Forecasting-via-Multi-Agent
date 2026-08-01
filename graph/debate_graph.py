"""
graph/debate_graph.py
==============================================================================
LangGraph StateGraph definition for the 3-round AI debate system.

Graph topology:
  START → round_1 → round_2 → round_3 → decision → END

Each round node calls all three agents (bull, bear, neutral) and appends
their responses to the state. The decision node produces the final verdict.
==============================================================================
"""

from __future__ import annotations

from typing import Any, Dict

from langgraph.graph import StateGraph, START, END

from graph.state import DebateState
from graph.nodes import node_round_1, node_round_2, node_round_3, node_decision
from utils.logger import get_logger

logger = get_logger(__name__)


def build_debate_graph(rounds: int = 3) -> Any:
    """
    Build and compile the LangGraph StateGraph for the debate system.

    Args:
        rounds: Number of debate rounds (1–3). Always includes round 1 and decision.
                Rounds 2 and 3 are added only if rounds >= 2 and >= 3.

    Returns:
        Compiled LangGraph runnable (supports .invoke() and .stream()).
    """
    logger.info("Building debate graph | rounds={}", rounds)

    # Create StateGraph with our typed state
    graph = StateGraph(DebateState)

    # ── Add Nodes ──────────────────────────────────────────────────────────────
    graph.add_node("round_1", node_round_1)

    if rounds >= 2:
        graph.add_node("round_2", node_round_2)

    if rounds >= 3:
        graph.add_node("round_3", node_round_3)

    graph.add_node("decision", node_decision)

    # ── Add Edges ──────────────────────────────────────────────────────────────
    graph.add_edge(START, "round_1")

    if rounds >= 3:
        graph.add_edge("round_1", "round_2")
        graph.add_edge("round_2", "round_3")
        graph.add_edge("round_3", "decision")
    elif rounds == 2:
        graph.add_edge("round_1", "round_2")
        graph.add_edge("round_2", "decision")
    else:
        graph.add_edge("round_1", "decision")

    graph.add_edge("decision", END)

    # Compile the graph into a runnable
    compiled = graph.compile()
    logger.info("✓ Debate graph compiled successfully | nodes={}", rounds + 1)
    return compiled


# ── Singleton compiled graph ───────────────────────────────────────────────────
# Built with default rounds from config. Engine can rebuild with custom rounds.
_default_graph = None


def get_debate_graph(rounds: int = 3):
    """
    Get (or build) the compiled debate graph.
    Uses a module-level singleton for efficiency.
    """
    global _default_graph
    if _default_graph is None:
        _default_graph = build_debate_graph(rounds)
    return _default_graph
