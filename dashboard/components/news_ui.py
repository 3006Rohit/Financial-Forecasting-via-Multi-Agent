"""
dashboard/components/news_ui.py
News cards with sentiment badges.
"""

from __future__ import annotations

from typing import Any, Dict, List

import streamlit as st


SENTIMENT_COLORS = {
    "POSITIVE": ("#00d4aa", "rgba(0,212,170,0.15)"),
    "NEGATIVE": ("#ff4757", "rgba(255,71,87,0.15)"),
    "NEUTRAL":  ("#ffd32a", "rgba(255,211,42,0.15)"),
}


def render_news_cards(news_articles: List[Dict[str, Any]], sentiment_data: Dict[str, Any] = None) -> None:
    """
    Render news articles as styled cards with sentiment badges.

    Args:
        news_articles: List of article dicts with title, url, source, published_at, sentiment.
        sentiment_data: Overall sentiment result dict.
    """
    if not news_articles:
        st.info("No news articles available for this ticker.")
        return

    # Sentiment overview banner
    if sentiment_data:
        overall = sentiment_data.get("overall_sentiment", "NEUTRAL")
        score = sentiment_data.get("overall_score", 0.0)
        pos = sentiment_data.get("positive_count", 0)
        neg = sentiment_data.get("negative_count", 0)
        neu = sentiment_data.get("neutral_count", 0)
        color, bg = SENTIMENT_COLORS.get(overall, ("#ffd32a", "rgba(255,211,42,0.1)"))

        st.markdown(
            f"""
            <div style="
                background: {bg};
                border: 1px solid {color};
                border-radius: 12px;
                padding: 16px 20px;
                margin-bottom: 16px;
                display: flex;
                align-items: center;
                gap: 20px;
            ">
                <div>
                    <div style="font-size:11px; color:#8892b0; text-transform:uppercase; letter-spacing:1px;">Overall News Sentiment</div>
                    <div style="font-size:22px; font-weight:800; color:{color}; margin-top:2px;">{overall}</div>
                </div>
                <div style="color:#8892b0; font-size:13px;">
                    Score: <span style="color:{color}; font-weight:600;">{score:+.3f}</span>
                </div>
                <div style="color:#8892b0; font-size:13px;">
                    🟢 {pos} Positive &nbsp; 🔴 {neg} Negative &nbsp; 🟡 {neu} Neutral
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # LLM Summary
        llm_summary = sentiment_data.get("llm_summary", "")
        if llm_summary:
            with st.expander("🤖 AI Sentiment Summary", expanded=True):
                st.markdown(
                    f'<div style="font-size:14px; color:#c8d6e5; line-height:1.7;">{llm_summary}</div>',
                    unsafe_allow_html=True,
                )

    st.markdown(f"### 📰 Recent News ({len(news_articles)} articles)")

    for article in news_articles:
        sentiment = article.get("sentiment", "NEUTRAL")
        color, bg = SENTIMENT_COLORS.get(sentiment.upper(), ("#ffd32a", "rgba(255,211,42,0.1)"))
        score = article.get("sentiment_score", 0.0)
        title = article.get("title", "Untitled")
        source = article.get("source", "Unknown")
        published = article.get("published_at", "N/A")
        url = article.get("url", "#")
        summary = article.get("summary", "")

        st.markdown(
            f"""
            <div class="news-card">
                <div class="news-title">
                    <a href="{url}" target="_blank" style="color: #e8eaf6; text-decoration: none;">
                        {title}
                    </a>
                </div>
                {"<div style='font-size:12px; color:#8892b0; margin: 4px 0 8px 0;'>" + summary[:200] + "...</div>" if summary else ""}
                <div class="news-meta">
                    <span>📰 {source}</span>
                    <span>🕐 {published[:16] if len(published) > 16 else published}</span>
                    <span class="sentiment-pill {sentiment.upper()}"
                          style="background:{bg}; color:{color};">
                        {sentiment} ({score:+.2f})
                    </span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
