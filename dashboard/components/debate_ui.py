"""
dashboard/components/debate_ui.py
Three-column agent debate view and transcript display.
"""

from __future__ import annotations

from typing import Any, Dict, List

import streamlit as st

from utils.helpers import signal_to_color


def render_debate_columns(full_transcript: List[Dict[str, Any]]) -> None:
    """
    Render a three-column view of agent responses by round.
    Each round shows the debate evolving across all three agents.
    """
    if not full_transcript:
        st.info("No debate transcript available. Run an analysis first.")
        return

    for round_data in full_transcript:
        round_num = round_data.get("round", 0)
        round_labels = {1: "🥊 Initial Positions", 2: "⚔️ Rebuttals", 3: "🏆 Final Verdicts"}
        st.markdown(
            f"""
            <div style="
                background: linear-gradient(135deg, #0f1629, #1a2540);
                border: 1px solid #1e2d4d;
                border-left: 4px solid #1e90ff;
                border-radius: 12px;
                padding: 14px 18px;
                margin: 16px 0 10px 0;
            ">
                <span style="color: #1e90ff; font-weight: 700; font-size: 16px;">
                    Round {round_num} — {round_labels.get(round_num, f'Round {round_num}')}
                </span>
            </div>
            """,
            unsafe_allow_html=True,
        )

        bull = round_data.get("bull", {})
        bear = round_data.get("bear", {})
        neutral = round_data.get("neutral", {})

        col1, col2, col3 = st.columns(3)

        with col1:
            _render_agent_column(bull, "bull", "🐂", "Bullish Agent", "#00d4aa")
        with col2:
            _render_agent_column(bear, "bear", "🐻", "Bearish Agent", "#ff4757")
        with col3:
            _render_agent_column(neutral, "neutral", "⚖️", "Neutral Agent", "#ffd32a")


def _render_agent_column(
    agent_data: Dict[str, Any],
    agent_type: str,
    emoji: str,
    display_name: str,
    color: str,
) -> None:
    """Render a single agent's column for a given round."""
    if not agent_data:
        st.markdown(
            f'<div style="background:#131d35; border-radius:12px; padding:20px; text-align:center; color:#4a5568;">No response</div>',
            unsafe_allow_html=True,
        )
        return

    confidence = agent_data.get("confidence", 0)
    score = agent_data.get("score", 50)
    summary = agent_data.get("summary", "No summary available.")
    reasoning = agent_data.get("reasoning", "No reasoning available.")
    latency = agent_data.get("latency_ms", 0)

    # Score key varies by agent type
    score_key = {"bull": "bullish_score", "bear": "bearish_score", "neutral": "neutral_score"}
    display_score = agent_data.get(score_key.get(agent_type, "score"), score)

    st.markdown(
        f"""
        <div class="agent-card {agent_type}">
            <div class="agent-header">
                <div class="agent-avatar {agent_type}">{emoji}</div>
                <div>
                    <div class="agent-name">{display_name}</div>
                    <span style="font-size:10px; color:#8892b0;">{latency:.0f}ms</span>
                </div>
            </div>

            <div style="display:flex; gap:8px; margin-bottom:12px; flex-wrap:wrap;">
                <span class="score-badge" style="background:rgba({_hex_to_rgb(color)},0.2); color:{color};">
                    Score: {display_score:.1f}
                </span>
                <span class="score-badge" style="background:rgba(255,255,255,0.05); color:#8892b0;">
                    Conf: {confidence:.1f}%
                </span>
            </div>

            <div style="font-size:13px; color:#c8d6e5; line-height:1.6; margin-bottom:12px;">
                {summary[:300]}{"..." if len(summary) > 300 else ""}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Expandable reasoning
    with st.expander(f"📖 Full Reasoning", expanded=False):
        st.markdown(
            f'<div style="font-size:13px; color:#8892b0; line-height:1.7; white-space:pre-wrap;">{reasoning}</div>',
            unsafe_allow_html=True,
        )

        # Catalysts / Risks / Uncertainties
        if agent_type == "bull" and agent_data.get("key_catalysts"):
            st.markdown("**🚀 Key Catalysts:**")
            for c in agent_data["key_catalysts"]:
                st.markdown(f"- {c}")
        elif agent_type == "bear" and agent_data.get("key_risks"):
            st.markdown("**⚠️ Key Risks:**")
            for r in agent_data["key_risks"]:
                st.markdown(f"- {r}")
        elif agent_type == "neutral" and agent_data.get("key_uncertainties"):
            st.markdown("**❓ Key Uncertainties:**")
            for u in agent_data["key_uncertainties"]:
                st.markdown(f"- {u}")


def render_debate_history(debate_history: List[str]) -> None:
    """Render the full debate history as a conversation transcript."""
    if not debate_history:
        st.info("No debate history yet.")
        return

    st.markdown("### 📜 Full Debate Transcript")
    for i, entry in enumerate(debate_history):
        with st.expander(f"Round {i+1} Summary", expanded=(i == len(debate_history) - 1)):
            st.markdown(
                f'<div style="font-family: JetBrains Mono, monospace; font-size: 12px; '
                f'color: #8892b0; white-space: pre-wrap; line-height: 1.7;">{entry}</div>',
                unsafe_allow_html=True,
            )


def _hex_to_rgb(hex_color: str) -> str:
    """Convert #RRGGBB to 'R,G,B' string."""
    hex_color = hex_color.lstrip("#")
    try:
        r, g, b = int(hex_color[0:2], 16), int(hex_color[2:4], 16), int(hex_color[4:6], 16)
        return f"{r},{g},{b}"
    except Exception:
        return "158,158,158"
