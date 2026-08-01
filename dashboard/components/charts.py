"""
dashboard/components/charts.py
==============================================================================
Plotly chart components for the Streamlit dashboard.

Charts:
  - Candlestick + Volume
  - Moving Averages overlay
  - RSI
  - MACD
  - Bollinger Bands
  - Gauge charts
==============================================================================
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

# ── Colour palette ─────────────────────────────────────────────────────────────
BG = "#0a0e1a"
BG_PAPER = "#0f1629"
GRID_COLOR = "#1e2d4d"
TEXT_COLOR = "#8892b0"
GREEN = "#00d4aa"
RED = "#ff4757"
YELLOW = "#ffd32a"
BLUE = "#1e90ff"
PURPLE = "#a55eea"
ORANGE = "#fd9644"


def _base_layout(title: str = "", height: int = 400) -> dict:
    """Shared dark-theme layout for all charts."""
    return dict(
        title=dict(text=title, font=dict(color="#e8eaf6", size=14, family="Inter")),
        paper_bgcolor=BG_PAPER,
        plot_bgcolor=BG,
        font=dict(color=TEXT_COLOR, family="Inter", size=11),
        xaxis=dict(
            gridcolor=GRID_COLOR, showgrid=True,
            zeroline=False, showspikes=True,
            spikecolor=TEXT_COLOR, spikethickness=1,
        ),
        yaxis=dict(gridcolor=GRID_COLOR, showgrid=True, zeroline=False),
        height=height,
        margin=dict(l=50, r=20, t=50, b=40),
        legend=dict(
            bgcolor="rgba(0,0,0,0)", bordercolor=GRID_COLOR,
            font=dict(color=TEXT_COLOR),
        ),
        hovermode="x unified",
        dragmode="pan",
    )


def candlestick_chart(
    ohlcv: pd.DataFrame,
    ticker: str,
    show_volume: bool = True,
    ema_periods: List[int] = None,
) -> go.Figure:
    """
    Interactive Plotly candlestick chart with volume bars and optional EMA overlays.

    Args:
        ohlcv:      DataFrame with Open/High/Low/Close/Volume columns.
        ticker:     Stock symbol for the title.
        show_volume: Whether to display volume subplot.
        ema_periods: List of EMA periods to overlay (e.g., [20, 50, 200]).

    Returns:
        Plotly Figure.
    """
    if ohlcv is None or ohlcv.empty:
        fig = go.Figure()
        fig.update_layout(**_base_layout(f"{ticker} — No Data"))
        return fig

    ema_periods = ema_periods or [20, 50, 200]
    rows = 2 if show_volume else 1
    row_heights = [0.7, 0.3] if show_volume else [1.0]

    fig = make_subplots(
        rows=rows, cols=1,
        shared_xaxes=True,
        vertical_spacing=0.04,
        row_heights=row_heights,
        subplot_titles=("", "Volume") if show_volume else ("",),
    )

    df = ohlcv.copy()
    df.columns = [c.capitalize() for c in df.columns]
    dates = df.index

    # ── Candlestick ──────────────────────────────────────────────────────────
    fig.add_trace(
        go.Candlestick(
            x=dates,
            open=df["Open"], high=df["High"],
            low=df["Low"], close=df["Close"],
            name=ticker,
            increasing_line_color=GREEN,
            decreasing_line_color=RED,
            increasing_fillcolor=GREEN,
            decreasing_fillcolor=RED,
            line_width=1,
        ),
        row=1, col=1,
    )

    # ── EMA Overlays ──────────────────────────────────────────────────────────
    ema_colors = [BLUE, ORANGE, PURPLE]
    for i, period in enumerate(ema_periods):
        if len(df) >= period:
            ema = df["Close"].ewm(span=period, adjust=False).mean()
            fig.add_trace(
                go.Scatter(
                    x=dates, y=ema,
                    name=f"EMA {period}",
                    line=dict(color=ema_colors[i % 3], width=1.5, dash="dot"),
                    opacity=0.8,
                ),
                row=1, col=1,
            )

    # ── Volume Bars ───────────────────────────────────────────────────────────
    if show_volume:
        colours = [GREEN if c >= o else RED
                   for c, o in zip(df["Close"], df["Open"])]
        fig.add_trace(
            go.Bar(
                x=dates,
                y=df["Volume"],
                name="Volume",
                marker_color=colours,
                opacity=0.6,
            ),
            row=2, col=1,
        )

    layout = _base_layout(f"{ticker} — Price Chart", height=520)
    layout["xaxis_rangeslider_visible"] = False
    layout["paper_bgcolor"] = BG_PAPER
    layout["plot_bgcolor"] = BG
    for key in ["xaxis2", "yaxis2"]:
        layout[key] = dict(gridcolor=GRID_COLOR, showgrid=True, zeroline=False)

    fig.update_layout(**layout)
    return fig


def rsi_chart(dates: List, rsi_values: List, ticker: str = "") -> go.Figure:
    """RSI line chart with overbought/oversold zones."""
    fig = go.Figure()

    fig.add_trace(go.Scatter(
        x=dates, y=rsi_values, name="RSI",
        line=dict(color=BLUE, width=2),
        fill="tozeroy", fillcolor="rgba(30,144,255,0.05)",
    ))
    fig.add_hline(y=70, line_dash="dash", line_color=RED, opacity=0.5, annotation_text="Overbought (70)")
    fig.add_hline(y=30, line_dash="dash", line_color=GREEN, opacity=0.5, annotation_text="Oversold (30)")
    fig.add_hrect(y0=70, y1=100, fillcolor="rgba(255,71,87,0.05)", line_width=0)
    fig.add_hrect(y0=0, y1=30, fillcolor="rgba(0,212,170,0.05)", line_width=0)

    layout = _base_layout(f"RSI — {ticker}", height=220)
    layout["yaxis"] = dict(range=[0, 100], gridcolor=GRID_COLOR, showgrid=True)
    fig.update_layout(**layout)
    return fig


def macd_chart(
    dates: List,
    macd: List, signal: List, histogram: List,
    ticker: str = "",
) -> go.Figure:
    """MACD chart with histogram."""
    fig = go.Figure()

    hist_colours = [GREEN if h >= 0 else RED for h in histogram]
    fig.add_trace(go.Bar(x=dates, y=histogram, name="Histogram",
                          marker_color=hist_colours, opacity=0.7))
    fig.add_trace(go.Scatter(x=dates, y=macd, name="MACD",
                              line=dict(color=BLUE, width=2)))
    fig.add_trace(go.Scatter(x=dates, y=signal, name="Signal",
                              line=dict(color=ORANGE, width=2, dash="dash")))
    fig.add_hline(y=0, line_color=GRID_COLOR, line_width=1)

    fig.update_layout(**_base_layout(f"MACD — {ticker}", height=220))
    return fig


def bollinger_chart(
    dates: List,
    close: List, upper: List, middle: List, lower: List,
    ticker: str = "",
) -> go.Figure:
    """Bollinger Bands chart."""
    fig = go.Figure()

    fig.add_trace(go.Scatter(x=dates, y=upper, name="Upper Band",
                              line=dict(color=RED, width=1, dash="dash"), opacity=0.7))
    fig.add_trace(go.Scatter(x=dates, y=lower, name="Lower Band",
                              line=dict(color=GREEN, width=1, dash="dash"),
                              fill="tonexty", fillcolor="rgba(30,144,255,0.05)", opacity=0.7))
    fig.add_trace(go.Scatter(x=dates, y=middle, name="Middle (SMA20)",
                              line=dict(color=BLUE, width=1.5, dash="dot")))
    fig.add_trace(go.Scatter(x=dates, y=close, name="Close",
                              line=dict(color=YELLOW, width=2)))

    fig.update_layout(**_base_layout(f"Bollinger Bands — {ticker}", height=300))
    return fig


def score_gauge(
    score: float,
    title: str = "Overall Score",
    color: str = BLUE,
) -> go.Figure:
    """Circular gauge chart for scores (0–100)."""
    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=score,
        title=dict(text=title, font=dict(size=14, color=TEXT_COLOR, family="Inter")),
        gauge=dict(
            axis=dict(
                range=[0, 100],
                tickcolor=TEXT_COLOR,
                tickfont=dict(color=TEXT_COLOR, size=10),
            ),
            bar=dict(color=color, thickness=0.3),
            bgcolor=GRID_COLOR,
            steps=[
                dict(range=[0, 25], color="rgba(255,71,87,0.15)"),
                dict(range=[25, 40], color="rgba(255,71,87,0.08)"),
                dict(range=[40, 60], color="rgba(255,211,42,0.08)"),
                dict(range=[60, 75], color="rgba(0,212,170,0.08)"),
                dict(range=[75, 100], color="rgba(0,212,170,0.15)"),
            ],
            threshold=dict(
                line=dict(color="white", width=3),
                thickness=0.8,
                value=score,
            ),
        ),
        number=dict(
            font=dict(size=36, color="#e8eaf6", family="JetBrains Mono"),
            suffix="/100",
        ),
    ))

    fig.update_layout(
        paper_bgcolor=BG_PAPER,
        height=220,
        margin=dict(l=30, r=30, t=50, b=10),
        font=dict(color=TEXT_COLOR, family="Inter"),
    )
    return fig


def probability_bar_chart(
    buy_prob: float,
    hold_prob: float,
    sell_prob: float,
) -> go.Figure:
    """Horizontal bar chart showing buy/hold/sell probabilities."""
    fig = go.Figure()

    categories = ["SELL", "HOLD", "BUY"]
    values = [sell_prob * 100, hold_prob * 100, buy_prob * 100]
    colors = [RED, YELLOW, GREEN]

    for cat, val, col in zip(categories, values, colors):
        fig.add_trace(go.Bar(
            x=[val], y=[cat],
            orientation="h",
            name=cat,
            marker_color=col,
            text=f"{val:.1f}%",
            textposition="inside",
            insidetextanchor="middle",
        ))

    layout = _base_layout("Signal Probabilities", height=160)
    layout["xaxis"] = dict(range=[0, 100], title="Probability (%)", gridcolor=GRID_COLOR)
    layout["yaxis"] = dict(showgrid=False)
    layout["margin"] = dict(l=60, r=20, t=40, b=30)
    fig.update_layout(
        **layout,
        barmode="overlay",
        showlegend=False,
    )
    return fig
