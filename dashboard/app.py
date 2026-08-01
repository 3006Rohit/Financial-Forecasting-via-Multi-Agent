"""
dashboard/app.py
==============================================================================
Multi-Agent Debate System — Streamlit Dashboard

Bloomberg/TradingView-inspired dark-themed financial UI.

9 Tabs:
  1. Overview          — Company info, description, key stats
  2. Price Analysis    — Interactive candlestick, volume, EMAs
  3. Technical         — Indicator cards with colour coding
  4. Fundamentals      — KPI cards for all financial metrics
  5. News & Sentiment  — News cards with sentiment badges
  6. AI Debate         — 3-agent debate transcript
  7. Final Decision    — Investment recommendation with gauges
  8. History           — Stored predictions and accuracy
  9. Portfolio         — Watchlist management

Run with:
  streamlit run dashboard/app.py
==============================================================================
"""

from __future__ import annotations

import sys
import os

# ── Ensure project root is on sys.path ────────────────────────────────────────
# This is required when running:  streamlit run dashboard/app.py
# It adds the parent of 'dashboard/' (i.e., the project root) so that
# local packages like config, services, agents, etc. are importable.
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

import dataclasses
import time
from typing import Any, Dict, List, Optional

import pandas as pd
import streamlit as st

# ── Page config (MUST be first Streamlit call) ────────────────────────────────
st.set_page_config(
    page_title="AI Debate System — Financial Forecasting",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Local imports ──────────────────────────────────────────────────────────────
from config.config import settings
from debate.engine import DebateEngine, DebateResult
from database.db import db
from utils.cache import get_cache_stats, invalidate_ticker
from utils.helpers import format_large_number, format_number, score_to_signal, signal_to_color
from utils.logger import get_logger

from dashboard.styles import inject_css
from dashboard.components.charts import (
    candlestick_chart, rsi_chart, macd_chart, bollinger_chart,
    score_gauge, probability_bar_chart,
)
from dashboard.components.metrics import (
    render_kpi_cards, render_indicator_cards, render_fundamental_cards,
)
from dashboard.components.debate_ui import render_debate_columns, render_debate_history
from dashboard.components.news_ui import render_news_cards

logger = get_logger(__name__)

# ── Inject CSS ─────────────────────────────────────────────────────────────────
st.markdown(inject_css(), unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
# Session State Initialisation
# ══════════════════════════════════════════════════════════════════════════════

def _init_session_state() -> None:
    defaults = {
        "result": None,
        "ticker": "AAPL",
        "loading": False,
        "last_error": None,
        "portfolio": [],
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


_init_session_state()


# ══════════════════════════════════════════════════════════════════════════════
# Sidebar
# ══════════════════════════════════════════════════════════════════════════════

def render_sidebar() -> tuple:
    """Render the sidebar and return (ticker, model, rounds)."""
    with st.sidebar:
        # Logo / Header
        st.markdown(
            """
            <div style="text-align: center; padding: 10px 0 20px 0;">
                <div style="font-size: 32px;">🤖</div>
                <div style="font-size: 16px; font-weight: 800; color: #1e90ff; letter-spacing: 1px;">
                    AI DEBATE SYSTEM
                </div>
                <div style="font-size: 11px; color: #8892b0; letter-spacing: 1px;">
                    FINANCIAL FORECASTING
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.divider()

        # ── Stock Input ────────────────────────────────────────────────────────
        st.markdown("**📈 Stock Analysis**")
        ticker = st.text_input(
            "Ticker Symbol",
            value=st.session_state.ticker,
            placeholder="AAPL, TSLA, MSFT...",
            key="ticker_input",
        ).upper().strip()

        # Quick tickers
        st.markdown("<div style='font-size:11px; color:#8892b0;'>Quick Select:</div>", unsafe_allow_html=True)
        quick_cols = st.columns(4)
        for i, qt in enumerate(["AAPL", "TSLA", "MSFT", "NVDA"]):
            with quick_cols[i]:
                if st.button(qt, key=f"quick_{qt}", use_container_width=True):
                    ticker = qt
                    st.session_state.ticker = qt

        st.divider()

        # ── Model Selection ────────────────────────────────────────────────────
        st.markdown("**🧠 LLM Model**")
        model = st.selectbox(
            "Ollama Model",
            options=settings.supported_models,
            index=settings.supported_models.index(settings.ollama_model)
            if settings.ollama_model in settings.supported_models
            else 0,
            help="Model must be pulled via: ollama pull <model>",
        )

        st.divider()

        # ── Debate Settings ────────────────────────────────────────────────────
        st.markdown("**⚔️ Debate Settings**")
        rounds = st.slider(
            "Debate Rounds",
            min_value=1, max_value=3,
            value=settings.debate_rounds,
            help="More rounds = deeper analysis but longer wait time",
        )
        st.caption(f"Estimated time: ~{rounds * 2}–{rounds * 5} minutes")

        st.divider()

        # ── Run Button ─────────────────────────────────────────────────────────
        run_btn = st.button(
            "🚀  Run AI Debate Analysis",
            use_container_width=True,
            type="primary",
        )

        # Refresh (clear cache)
        if st.button("🔄  Clear Cache & Refresh", use_container_width=True):
            invalidate_ticker(ticker)
            st.success(f"Cache cleared for {ticker}")

        st.divider()

        # ── API Status ─────────────────────────────────────────────────────────
        st.markdown("**🔌 API Status**")
        _render_api_status()

        st.divider()

        # ── Cache Stats ────────────────────────────────────────────────────────
        cache = get_cache_stats()
        st.markdown("**📦 Cache**")
        st.caption(
            f"Size: {cache['current_size']}/{cache['max_size']} | "
            f"Hit rate: {cache['hit_rate']:.1%}"
        )

    return ticker, model, rounds, run_btn


def _render_api_status() -> None:
    """Show API and Ollama status indicators."""
    try:
        import requests
        resp = requests.get(f"{settings.ollama_base_url}/api/tags", timeout=3)
        if resp.ok:
            models = [m.get("name", "") for m in resp.json().get("models", [])]
            st.markdown(
                f'<div style="font-size:12px;"><span class="live-dot"></span>'
                f'<span style="color:#00d4aa;">Ollama Connected</span></div>',
                unsafe_allow_html=True,
            )
            if models:
                st.caption(f"Models: {', '.join(models[:3])}{'...' if len(models)>3 else ''}")
        else:
            st.error("Ollama: Error")
    except Exception:
        st.markdown(
            '<div style="font-size:12px; color:#ff4757;">⚠ Ollama Offline</div>',
            unsafe_allow_html=True,
        )
        st.caption(f"Start: ollama serve")

    # yfinance: always available
    st.markdown(
        '<div style="font-size:12px;"><span style="color:#00d4aa;">✓</span> yfinance (free)</div>',
        unsafe_allow_html=True,
    )
    if settings.has_alpha_vantage:
        st.markdown('<div style="font-size:12px;"><span style="color:#00d4aa;">✓</span> Alpha Vantage</div>', unsafe_allow_html=True)
    if settings.has_finnhub:
        st.markdown('<div style="font-size:12px;"><span style="color:#00d4aa;">✓</span> Finnhub</div>', unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
# Tab Renderers
# ══════════════════════════════════════════════════════════════════════════════

def render_overview_tab(result: DebateResult) -> None:
    """Tab 1: Company overview."""
    md = result.market_data
    st.markdown(f"## {md.get('company_name', result.ticker)} ({result.ticker})")

    info_cols = st.columns([2, 1, 1])
    with info_cols[0]:
        st.markdown(
            f"""
            <div style="background:#131d35; border-radius:12px; padding:20px; border:1px solid #1e2d4d;">
                <div style="font-size:11px; color:#8892b0; text-transform:uppercase; letter-spacing:1px; margin-bottom:8px;">Company Description</div>
                <div style="font-size:14px; color:#c8d6e5; line-height:1.7;">{md.get('description', 'No description available.')[:800]}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with info_cols[1]:
        for label, value in [
            ("Sector", md.get("sector", "N/A")),
            ("Industry", md.get("industry", "N/A")),
            ("Exchange", md.get("exchange", "N/A")),
            ("Country", md.get("country", "N/A")),
            ("Currency", md.get("currency", "USD")),
        ]:
            st.markdown(
                f'<div class="metric-card" style="margin-bottom:8px;"><div class="metric-label">{label}</div><div class="metric-value" style="font-size:14px;">{value}</div></div>',
                unsafe_allow_html=True,
            )
    with info_cols[2]:
        for label, value in [
            ("Market Cap", format_large_number(md.get("market_cap", 0))),
            ("Shares Out.", format_large_number(md.get("shares_outstanding", 0))),
            ("52W High", f"${md.get('week_52_high', 0):,.2f}"),
            ("52W Low", f"${md.get('week_52_low', 0):,.2f}"),
            ("Avg Volume", format_large_number(md.get("avg_volume", 0))),
        ]:
            st.markdown(
                f'<div class="metric-card" style="margin-bottom:8px;"><div class="metric-label">{label}</div><div class="metric-value" style="font-size:14px;">{value}</div></div>',
                unsafe_allow_html=True,
            )

    if md.get("website"):
        st.markdown(f"🌐 [Visit Website]({md['website']})")


def render_price_analysis_tab(result: DebateResult) -> None:
    """Tab 2: Interactive price charts."""
    from services.market_data import MarketDataService
    ohlcv = MarketDataService().get_ohlcv(result.ticker)
    ind = result.indicators

    # Main candlestick
    st.plotly_chart(
        candlestick_chart(ohlcv, result.ticker, show_volume=True, ema_periods=[20, 50, 200]),
        use_container_width=True,
    )

    # Sub-charts in columns
    col1, col2 = st.columns(2)
    dates = result.market_data  # We'll use indicator dates

    with col1:
        if ohlcv is not None and not ohlcv.empty:
            from ta.momentum import RSIIndicator
            close = ohlcv["Close"] if "Close" in ohlcv.columns else ohlcv.iloc[:, 3]
            rsi_vals = RSIIndicator(close=close, window=14, fillna=True).rsi().tolist()
            dates_list = [str(d.date()) for d in ohlcv.index]
            st.plotly_chart(rsi_chart(dates_list, rsi_vals, result.ticker), use_container_width=True)

    with col2:
        if ohlcv is not None and not ohlcv.empty:
            from ta.trend import MACD as MACDIndicator
            close = ohlcv["Close"] if "Close" in ohlcv.columns else ohlcv.iloc[:, 3]
            macd_ind = MACDIndicator(close=close, window_slow=26, window_fast=12, window_sign=9, fillna=True)
            dates_list = [str(d.date()) for d in ohlcv.index]
            st.plotly_chart(
                macd_chart(dates_list, macd_ind.macd().tolist(),
                           macd_ind.macd_signal().tolist(), macd_ind.macd_diff().tolist(), result.ticker),
                use_container_width=True,
            )

    # Bollinger Bands
    if ohlcv is not None and not ohlcv.empty:
        from ta.volatility import BollingerBands
        close = ohlcv["Close"] if "Close" in ohlcv.columns else ohlcv.iloc[:, 3]
        bb = BollingerBands(close=close, window=20, window_dev=2, fillna=True)
        dates_list = [str(d.date()) for d in ohlcv.index]
        st.plotly_chart(
            bollinger_chart(dates_list, close.tolist(), bb.bollinger_hband().tolist(),
                            bb.bollinger_mavg().tolist(), bb.bollinger_lband().tolist(), result.ticker),
            use_container_width=True,
        )


def render_technical_tab(result: DebateResult) -> None:
    """Tab 3: Technical indicators with colour coding."""
    tech_score = result.technical_score
    tech_overall = result.technical_overall

    score_col, desc_col = st.columns([1, 3])
    with score_col:
        signal_color = "#00d4aa" if tech_overall == "BULLISH" else "#ff4757" if tech_overall == "BEARISH" else "#ffd32a"
        st.plotly_chart(score_gauge(tech_score, "Technical Score", signal_color), use_container_width=True)
    with desc_col:
        st.markdown(
            f"""
            <div style="background:#131d35; border-radius:12px; padding:20px; border:1px solid #1e2d4d; margin-top:20px;">
                <div style="font-size:24px; font-weight:800; color:{signal_color};">{tech_overall}</div>
                <div style="font-size:13px; color:#8892b0; margin-top:8px;">
                    Technical indicators score: {tech_score:.1f}/100 ({tech_overall.lower()} bias)
                </div>
                <div style="font-size:12px; color:#4a5568; margin-top:8px;">
                    Based on {len(result.indicator_signals)} indicators calculated from {settings.price_history_days} days of price history.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.divider()
    render_indicator_cards(result.indicator_signals)


def render_final_decision_tab(result: DebateResult) -> None:
    """Tab 7: Final investment recommendation."""
    if not result.final_decision:
        st.warning("No decision available. Please run an analysis.")
        return

    fd_dict = dataclasses.asdict(result.final_decision)
    signal = fd_dict.get("investment_signal", "HOLD")
    score = fd_dict.get("overall_score", 50.0)
    confidence = fd_dict.get("overall_confidence", 50.0)
    risk_label = fd_dict.get("risk_label", "MEDIUM")
    signal_color = signal_to_color(signal)

    # Main signal banner
    st.markdown(
        f"""
        <div class="signal-banner" style="border-color: {signal_color};">
            <div style="font-size:14px; color:#8892b0; letter-spacing:2px; margin-bottom:8px;">AI INVESTMENT SIGNAL</div>
            <div class="signal-text" style="color: {signal_color};">{signal}</div>
            <div class="signal-score">Score: {score:.1f}/100 | Confidence: {confidence:.1f}%</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown("")

    # Gauge charts row
    gauge_cols = st.columns(3)
    with gauge_cols[0]:
        st.plotly_chart(score_gauge(score, "Overall Score", signal_color), use_container_width=True)
    with gauge_cols[1]:
        st.plotly_chart(score_gauge(confidence, "Confidence", "#1e90ff"), use_container_width=True)
    with gauge_cols[2]:
        risk_score = fd_dict.get("risk_score", 50.0)
        risk_color = "#ff4757" if risk_score > 65 else "#ffd32a" if risk_score > 40 else "#00d4aa"
        st.plotly_chart(score_gauge(risk_score, "Risk Score", risk_color), use_container_width=True)

    # Probability chart
    st.plotly_chart(
        probability_bar_chart(
            fd_dict.get("buy_probability", 0.5),
            fd_dict.get("hold_probability", 0.0),
            fd_dict.get("sell_probability", 0.5),
        ),
        use_container_width=True,
    )

    # Explanation
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**🎯 Short Summary**")
        st.markdown(
            f'<div style="background:#131d35; border-radius:10px; padding:14px; color:#c8d6e5; font-size:13px; line-height:1.7;">{fd_dict.get("short_explanation", "")}</div>',
            unsafe_allow_html=True,
        )
    with col2:
        st.markdown("**📋 Risk Profile**")
        risk_color_map = {"LOW": "#00d4aa", "MEDIUM": "#ffd32a", "HIGH": "#ff4757", "VERY HIGH": "#cc0000"}
        risk_col = risk_color_map.get(risk_label.upper(), "#ffd32a")
        st.markdown(
            f"""
            <div style="background:#131d35; border-radius:10px; padding:14px;">
                <div style="font-size:22px; font-weight:800; color:{risk_col}; margin-bottom:8px;">{risk_label}</div>
                <div style="font-size:13px; color:#8892b0;">Trend: <span style="color:#e8eaf6; font-weight:600;">{fd_dict.get("trend_direction", "NEUTRAL")}</span></div>
                <div style="font-size:13px; color:#8892b0; margin-top:4px;">Risk Score: <span style="color:{risk_col}; font-weight:600;">{risk_score:.1f}/100</span></div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # Long explanation
    with st.expander("📖 Full AI Analysis", expanded=False):
        st.markdown(
            f'<div style="font-size:13px; color:#c8d6e5; line-height:1.8; white-space:pre-wrap;">{fd_dict.get("long_explanation", "")}</div>',
            unsafe_allow_html=True,
        )

    # Catalysts & Risks
    cat_col, risk_col_ui = st.columns(2)
    with cat_col:
        catalysts = fd_dict.get("key_catalysts", [])
        if catalysts:
            st.markdown("**🚀 Key Bullish Catalysts**")
            for c in catalysts:
                st.markdown(f"✅ {c}")
    with risk_col_ui:
        risks = fd_dict.get("key_risks", [])
        if risks:
            st.markdown("**⚠️ Key Risk Factors**")
            for r in risks:
                st.markdown(f"🔴 {r}")

    # Agent score summary
    st.divider()
    st.markdown("### 📊 Agent Score Breakdown")
    agent_cols = st.columns(3)
    agent_data = [
        ("🐂 Bullish Agent", fd_dict.get("bull_score", 50), fd_dict.get("bull_confidence", 50), "#00d4aa"),
        ("🐻 Bearish Agent", fd_dict.get("bear_score", 50), fd_dict.get("bear_confidence", 50), "#ff4757"),
        ("⚖️ Neutral Agent", fd_dict.get("neutral_score", 50), fd_dict.get("neutral_confidence", 50), "#ffd32a"),
    ]
    for col, (name, score_val, conf_val, color) in zip(agent_cols, agent_data):
        with col:
            st.markdown(
                f"""
                <div style="background:#131d35; border-radius:12px; padding:16px; border-top:3px solid {color}; text-align:center;">
                    <div style="font-weight:700; color:{color}; margin-bottom:8px;">{name}</div>
                    <div style="font-size:32px; font-weight:900; font-family:'JetBrains Mono',monospace; color:#e8eaf6;">{score_val:.0f}</div>
                    <div style="font-size:11px; color:#8892b0;">Confidence: {conf_val:.1f}%</div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def render_history_tab() -> None:
    """Tab 8: Historical predictions."""
    st.markdown("## 📚 Prediction History")

    stats = db.get_statistics()
    stat_cols = st.columns(5)
    stat_items = [
        ("Total Runs", str(stats.get("total_predictions", 0))),
        ("Buy Signals", str(stats.get("buy_signals", 0))),
        ("Sell Signals", str(stats.get("sell_signals", 0))),
        ("Hold Signals", str(stats.get("hold_signals", 0))),
        ("Accuracy", f"{stats.get('accuracy_pct', 'N/A')}%" if stats.get("accuracy_pct") else "Pending"),
    ]
    for col, (label, val) in zip(stat_cols, stat_items):
        with col:
            st.markdown(
                f'<div class="kpi-card"><div class="kpi-label">{label}</div><div class="kpi-value">{val}</div></div>',
                unsafe_allow_html=True,
            )

    st.divider()
    predictions = db.get_predictions(limit=100)
    if not predictions:
        st.info("No predictions stored yet. Run your first analysis!")
        return

    df = pd.DataFrame(predictions)
    display_cols = ["ticker", "investment_signal", "overall_score", "risk_label",
                    "overall_confidence", "model_used", "duration_seconds", "created_at"]
    existing = [c for c in display_cols if c in df.columns]
    st.dataframe(df[existing], use_container_width=True, height=400)


def render_portfolio_tab() -> None:
    """Tab 9: Portfolio / watchlist."""
    st.markdown("## 💼 Portfolio Watchlist")

    # Add ticker
    add_col, btn_col = st.columns([3, 1])
    with add_col:
        new_ticker = st.text_input("Add Ticker to Watchlist", placeholder="AAPL", key="portfolio_input")
    with btn_col:
        st.markdown("<div style='margin-top:28px;'></div>", unsafe_allow_html=True)
        if st.button("➕ Add", key="add_portfolio"):
            if new_ticker:
                db.add_to_portfolio(new_ticker.upper().strip())
                st.success(f"Added {new_ticker.upper()} to watchlist!")

    portfolio = db.get_portfolio()
    if not portfolio:
        st.info("Your watchlist is empty. Add tickers above.")
        return

    st.markdown(f"### Your Watchlist ({len(portfolio)} tickers)")
    for item in portfolio:
        p_cols = st.columns([2, 2, 2, 1])
        with p_cols[0]:
            st.markdown(f"**{item['ticker']}** — {item.get('company_name', 'N/A')}")
        with p_cols[1]:
            signal = item.get("last_signal", "N/A")
            color = signal_to_color(signal)
            st.markdown(f'<span style="color:{color}; font-weight:700;">{signal}</span>', unsafe_allow_html=True)
        with p_cols[2]:
            last_score = item.get("last_score", 0)
            st.markdown(f"Score: {last_score:.1f}/100")
        with p_cols[3]:
            if st.button("🗑️", key=f"remove_{item['ticker']}"):
                db.remove_from_portfolio(item["ticker"])
                st.rerun()


# ══════════════════════════════════════════════════════════════════════════════
# Main App
# ══════════════════════════════════════════════════════════════════════════════

def main() -> None:
    """Main Streamlit application entry point."""
    ticker, model, rounds, run_btn = render_sidebar()

    # ── Page Header ────────────────────────────────────────────────────────────
    st.markdown(
        """
        <div style="padding: 10px 0 20px 0;">
            <h1 style="font-size: 28px; font-weight: 900; color: #e8eaf6; margin: 0;">
                🤖 Multi-Agent AI Debate System
                <span style="font-size: 14px; font-weight: 400; color: #8892b0; margin-left: 12px;">
                    Financial Forecasting via LangGraph
                </span>
            </h1>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # ── Run Analysis ───────────────────────────────────────────────────────────
    if run_btn or (st.session_state.result is None and ticker):
        if run_btn:
            st.session_state.ticker = ticker
            st.session_state.loading = True
            st.session_state.last_error = None

            with st.spinner(f"🤖 Running AI Debate Analysis for {ticker}..."):
                progress_bar = st.progress(0, "Collecting market data...")
                try:
                    progress_bar.progress(10, "Fetching data...")
                    engine = DebateEngine()
                    progress_bar.progress(20, "Calculating indicators...")
                    result = engine.run(ticker=ticker, model=model, rounds=rounds)
                    progress_bar.progress(100, "Done!")
                    time.sleep(0.3)
                    progress_bar.empty()

                    if result.success:
                        st.session_state.result = result
                        st.success(
                            f"✅ Analysis complete for {ticker} in {result.total_duration_seconds:.1f}s | "
                            f"Signal: {result.final_decision.investment_signal if result.final_decision else 'N/A'}"
                        )
                    else:
                        st.error(f"❌ Analysis failed: {result.error}")
                        st.session_state.last_error = result.error

                except Exception as exc:
                    logger.error("Dashboard run error: {}", exc, exc_info=True)
                    st.error(f"❌ Error: {str(exc)}")
                    st.session_state.last_error = str(exc)
                finally:
                    st.session_state.loading = False

    result: Optional[DebateResult] = st.session_state.result

    # ── No Data State ──────────────────────────────────────────────────────────
    if result is None:
        st.markdown(
            """
            <div style="
                background: linear-gradient(135deg, #0f1629, #131d35);
                border: 1px solid #1e2d4d;
                border-radius: 20px;
                padding: 60px;
                text-align: center;
                margin-top: 40px;
            ">
                <div style="font-size: 64px; margin-bottom: 20px;">🤖</div>
                <h2 style="color: #e8eaf6; font-size: 24px; margin-bottom: 12px;">
                    Ready to Debate
                </h2>
                <p style="color: #8892b0; font-size: 16px; max-width: 500px; margin: 0 auto 24px auto;">
                    Enter a stock ticker in the sidebar and click <strong style="color: #1e90ff;">Run AI Debate Analysis</strong>
                    to start the 3-agent debate powered by your local Ollama LLM.
                </p>
                <div style="display: flex; justify-content: center; gap: 30px; flex-wrap: wrap; color: #4a5568; font-size: 14px;">
                    <div>🐂 Bullish Agent</div>
                    <div>⚔️ vs</div>
                    <div>🐻 Bearish Agent</div>
                    <div>⚔️ vs</div>
                    <div>⚖️ Neutral Agent</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        return

    # ── Top KPI Cards ──────────────────────────────────────────────────────────
    fd_dict = dataclasses.asdict(result.final_decision) if result.final_decision else {}
    render_kpi_cards(result.market_data, fd_dict)

    st.markdown("---")

    # ── Main Tabs ──────────────────────────────────────────────────────────────
    tabs = st.tabs([
        "🏢 Overview",
        "📈 Price Analysis",
        "📊 Technical",
        "💰 Fundamentals",
        "📰 News & Sentiment",
        "🤖 AI Debate",
        "🎯 Final Decision",
        "📚 History",
        "💼 Portfolio",
    ])

    with tabs[0]:
        render_overview_tab(result)

    with tabs[1]:
        render_price_analysis_tab(result)

    with tabs[2]:
        render_technical_tab(result)

    with tabs[3]:
        render_fundamental_cards(result.fundamentals)

    with tabs[4]:
        render_news_cards(result.news_articles, result.sentiment)

    with tabs[5]:
        render_debate_columns(result.full_transcript)
        st.divider()
        render_debate_history(result.debate_history)

    with tabs[6]:
        render_final_decision_tab(result)

    with tabs[7]:
        render_history_tab()

    with tabs[8]:
        render_portfolio_tab()


if __name__ == "__main__":
    main()
