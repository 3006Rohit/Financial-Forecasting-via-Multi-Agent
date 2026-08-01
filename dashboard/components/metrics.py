"""
dashboard/components/metrics.py
KPI cards, indicator display, and fundamental metric components.
"""

from __future__ import annotations

import streamlit as st
from typing import Any, Dict, List, Optional

from utils.helpers import format_large_number, format_percentage, format_number, signal_to_color


def render_kpi_cards(market_data: Dict[str, Any], final_decision: Dict[str, Any]) -> None:
    """Render the top-row KPI metric cards."""
    price = market_data.get("current_price", 0.0)
    change = market_data.get("price_change", 0.0)
    change_pct = market_data.get("price_change_pct", 0.0)
    volume = market_data.get("volume", 0)
    avg_vol = market_data.get("avg_volume", 1)
    market_cap = market_data.get("market_cap", 0.0)
    score = final_decision.get("overall_score", 50.0) if final_decision else 50.0
    signal = final_decision.get("investment_signal", "N/A") if final_decision else "N/A"
    signal_color = signal_to_color(signal)

    change_icon = "▲" if change >= 0 else "▼"
    change_css = "positive" if change >= 0 else "negative"
    vol_ratio = (volume / avg_vol) if avg_vol > 0 else 1.0
    vol_indicator = "🔥" if vol_ratio > 1.5 else ("📉" if vol_ratio < 0.5 else "")

    cols = st.columns(6)
    kpis = [
        {
            "label": "CURRENT PRICE",
            "value": f"${price:,.2f}",
            "change": f"{change_icon} ${abs(change):.2f} ({change_pct:+.2f}%)",
            "change_css": change_css,
            "accent": "#1e90ff",
        },
        {
            "label": "MARKET CAP",
            "value": format_large_number(market_cap),
            "change": f"Exchange: {market_data.get('exchange', 'N/A')}",
            "change_css": "neutral",
            "accent": "#a55eea",
        },
        {
            "label": "VOLUME",
            "value": format_large_number(volume),
            "change": f"{vol_indicator} {vol_ratio:.1f}x avg",
            "change_css": "positive" if vol_ratio > 1.5 else "negative" if vol_ratio < 0.5 else "neutral",
            "accent": "#fd9644",
        },
        {
            "label": "52W HIGH",
            "value": f"${market_data.get('week_52_high', 0):,.2f}",
            "change": f"52W Low: ${market_data.get('week_52_low', 0):,.2f}",
            "change_css": "neutral",
            "accent": "#ffd32a",
        },
        {
            "label": "AI SCORE",
            "value": f"{score:.1f}/100",
            "change": f"Confidence: {final_decision.get('overall_confidence', 0):.1f}%",
            "change_css": "positive" if score >= 60 else "negative" if score <= 40 else "neutral",
            "accent": signal_color,
        },
        {
            "label": "SIGNAL",
            "value": signal,
            "change": f"Risk: {final_decision.get('risk_label', 'N/A')}",
            "change_css": "positive" if "BUY" in signal else "negative" if "SELL" in signal else "neutral",
            "accent": signal_color,
        },
    ]

    for col, kpi in zip(cols, kpis):
        with col:
            st.markdown(
                f"""
                <div class="kpi-card" style="border-left-color: {kpi['accent']};">
                    <div class="kpi-label">{kpi['label']}</div>
                    <div class="kpi-value" style="color: {kpi['accent']};">{kpi['value']}</div>
                    <div class="kpi-change {kpi['change_css']}">{kpi['change']}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def render_indicator_cards(signals: List[Dict[str, Any]]) -> None:
    """Render a colour-coded grid of technical indicator cards."""
    if not signals:
        st.info("No indicator signals available.")
        return

    # Group by category
    categories: Dict[str, List] = {}
    for sig in signals:
        cat = sig.get("category", "Other")
        categories.setdefault(cat, []).append(sig)

    for cat, sigs in categories.items():
        st.markdown(f"**{cat}**")
        cols = st.columns(min(len(sigs), 4))
        for i, sig in enumerate(sigs):
            col_idx = i % len(cols)
            with cols[col_idx]:
                color = sig.get("color", "#9E9E9E")
                signal_label = sig.get("signal", "NEUTRAL")
                bg_alpha = "0.15"
                st.markdown(
                    f"""
                    <div class="indicator-card" style="border-left: 3px solid {color}; background: rgba({_hex_to_rgb(color)},{bg_alpha});">
                        <div class="indicator-name">{sig.get('name', 'N/A')}</div>
                        <div class="indicator-value" style="color: {color};">{sig.get('value_str', 'N/A')}</div>
                        <div class="indicator-signal" style="color: {color};">{signal_label}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
        st.markdown("")


def render_fundamental_cards(fundamentals: Dict[str, Any]) -> None:
    """Render fundamental metrics in styled KPI cards."""
    sections = {
        "📊 Valuation": [
            ("Market Cap", format_large_number(fundamentals.get("market_cap", 0))),
            ("P/E Ratio", format_number(fundamentals.get("pe_ratio", 0))),
            ("P/B Ratio", format_number(fundamentals.get("pb_ratio", 0))),
            ("PEG Ratio", format_number(fundamentals.get("peg_ratio", 0))),
            ("EPS (TTM)", f"${fundamentals.get('eps_ttm', 0):.2f}"),
            ("Enterprise Value", format_large_number(fundamentals.get("enterprise_value", 0))),
        ],
        "📈 Profitability": [
            ("Revenue", format_large_number(fundamentals.get("revenue_ttm", 0))),
            ("Revenue Growth", format_percentage(fundamentals.get("revenue_growth_yoy_pct", 0) / 100)),
            ("Net Income", format_large_number(fundamentals.get("net_income", 0))),
            ("Profit Margin", f"{fundamentals.get('profit_margin_pct', 0):.1f}%"),
            ("Operating Margin", f"{fundamentals.get('operating_margin_pct', 0):.1f}%"),
            ("ROE", f"{fundamentals.get('roe_pct', 0):.1f}%"),
            ("ROA", f"{fundamentals.get('roa_pct', 0):.1f}%"),
            ("Free Cash Flow", format_large_number(fundamentals.get("free_cash_flow", 0))),
        ],
        "🏦 Balance Sheet": [
            ("Debt/Equity", format_number(fundamentals.get("debt_to_equity", 0))),
            ("Current Ratio", format_number(fundamentals.get("current_ratio", 0))),
            ("Beta", format_number(fundamentals.get("beta", 0))),
            ("Dividend Yield", f"{fundamentals.get('dividend_yield_pct', 0):.2f}%"),
        ],
    }

    for section_title, metrics in sections.items():
        st.markdown(f"### {section_title}")
        cols = st.columns(4)
        for i, (label, value) in enumerate(metrics):
            with cols[i % 4]:
                st.markdown(
                    f"""
                    <div class="metric-card">
                        <div class="metric-label">{label}</div>
                        <div class="metric-value">{value}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
        st.markdown("")


def _hex_to_rgb(hex_color: str) -> str:
    """Convert #RRGGBB to 'R,G,B' string."""
    hex_color = hex_color.lstrip("#")
    try:
        r, g, b = int(hex_color[0:2], 16), int(hex_color[2:4], 16), int(hex_color[4:6], 16)
        return f"{r},{g},{b}"
    except Exception:
        return "158,158,158"
