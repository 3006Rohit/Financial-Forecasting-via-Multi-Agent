"""
technical/signals.py
==============================================================================
Converts raw indicator values into trading signals (BULLISH/BEARISH/NEUTRAL)
with colour coding for the Streamlit dashboard.

Signal colours:
  Green  (#4CAF50) → BULLISH
  Yellow (#FFC107) → NEUTRAL
  Red    (#FF4444) → BEARISH
==============================================================================
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple

from technical.indicators import IndicatorResult
from utils.logger import get_logger

logger = get_logger(__name__)

# Colour constants
COLOR_BULLISH = "#4CAF50"
COLOR_NEUTRAL = "#FFC107"
COLOR_BEARISH = "#FF4444"
COLOR_GRAY    = "#9E9E9E"


@dataclass
class IndicatorSignal:
    """A single indicator's signal with display metadata."""
    name: str
    value: float
    value_str: str
    signal: str         # "BULLISH", "BEARISH", "NEUTRAL"
    color: str
    description: str
    category: str       # "Momentum", "Trend", "Volatility", "Volume"


class SignalGenerator:
    """
    Converts IndicatorResult values into a list of IndicatorSignal objects
    ready for display in the dashboard.
    """

    def generate(self, indicators: IndicatorResult) -> List[IndicatorSignal]:
        """
        Generate signals for all available indicators.

        Args:
            indicators: Computed IndicatorResult from TechnicalIndicators.

        Returns:
            List of IndicatorSignal objects, one per indicator.
        """
        signals = []

        # ── Momentum ───────────────────────────────────────────────────────
        signals.append(self._rsi_signal(indicators))
        signals.append(self._stochastic_signal(indicators))
        signals.append(self._momentum_signal(indicators))

        # ── Trend ──────────────────────────────────────────────────────────
        signals.append(self._macd_signal(indicators))
        signals.append(self._ema_trend_signal(indicators))
        signals.append(self._sma_trend_signal(indicators))
        signals.append(self._adx_signal(indicators))
        signals.append(self._cci_signal(indicators))
        signals.append(self._golden_death_cross_signal(indicators))

        # ── Volatility ─────────────────────────────────────────────────────
        signals.append(self._bb_signal(indicators))
        signals.append(self._atr_signal(indicators))
        signals.append(self._volatility_signal(indicators))

        # ── Volume ─────────────────────────────────────────────────────────
        signals.append(self._mfi_signal(indicators))
        signals.append(self._vwap_signal(indicators))
        signals.append(self._obv_signal(indicators))

        # ── Support / Resistance ───────────────────────────────────────────
        signals.append(self._support_resistance_signal(indicators))

        logger.debug(
            "Generated {} signals | Bullish={} | Bearish={} | Neutral={}",
            len(signals),
            sum(1 for s in signals if s.signal == "BULLISH"),
            sum(1 for s in signals if s.signal == "BEARISH"),
            sum(1 for s in signals if s.signal == "NEUTRAL"),
        )
        return signals

    def aggregate_score(self, signals: List[IndicatorSignal]) -> Tuple[float, str]:
        """
        Aggregate signals into a single 0–100 technical score.

        Returns:
            (score, overall_signal) tuple.
        """
        if not signals:
            return 50.0, "NEUTRAL"

        bullish = sum(1 for s in signals if s.signal == "BULLISH")
        bearish = sum(1 for s in signals if s.signal == "BEARISH")
        total = len(signals)

        # Score = % bullish * 100, adjusted so 50 = perfectly balanced
        score = (bullish / total) * 100
        overall = "BULLISH" if score >= 60 else "BEARISH" if score <= 40 else "NEUTRAL"
        return round(score, 1), overall

    def signals_to_dict(self, signals: List[IndicatorSignal]) -> Dict:
        """Convert signal list to dict for LLM context."""
        return {s.name: {"signal": s.signal, "value": s.value, "description": s.description}
                for s in signals}

    # ── Individual Signal Methods ──────────────────────────────────────────────

    def _rsi_signal(self, ind: IndicatorResult) -> IndicatorSignal:
        v = ind.rsi
        if v <= 30:
            sig, color, desc = "BULLISH", COLOR_BULLISH, "Oversold — potential reversal up"
        elif v >= 70:
            sig, color, desc = "BEARISH", COLOR_BEARISH, "Overbought — potential reversal down"
        else:
            sig, color, desc = "NEUTRAL", COLOR_NEUTRAL, "RSI in neutral zone (30–70)"
        return IndicatorSignal("RSI", v, f"{v:.1f}", sig, color, desc, "Momentum")

    def _stochastic_signal(self, ind: IndicatorResult) -> IndicatorSignal:
        k = ind.stoch_k
        d = ind.stoch_d
        if k < 20 and k > d:
            sig, color, desc = "BULLISH", COLOR_BULLISH, f"Stoch oversold, %K({k:.1f}) > %D({d:.1f}) — bullish crossover"
        elif k > 80 and k < d:
            sig, color, desc = "BEARISH", COLOR_BEARISH, f"Stoch overbought, %K({k:.1f}) < %D({d:.1f}) — bearish crossover"
        else:
            sig, color, desc = "NEUTRAL", COLOR_NEUTRAL, f"Stochastic neutral | %K={k:.1f} %D={d:.1f}"
        return IndicatorSignal("Stochastic", k, f"K={k:.1f} D={d:.1f}", sig, color, desc, "Momentum")

    def _momentum_signal(self, ind: IndicatorResult) -> IndicatorSignal:
        v = ind.momentum
        if v > 2:
            sig, color, desc = "BULLISH", COLOR_BULLISH, f"Strong positive momentum (+{v:.1f}%)"
        elif v < -2:
            sig, color, desc = "BEARISH", COLOR_BEARISH, f"Strong negative momentum ({v:.1f}%)"
        else:
            sig, color, desc = "NEUTRAL", COLOR_NEUTRAL, f"Weak momentum ({v:.2f}%)"
        return IndicatorSignal("Momentum (ROC)", v, f"{v:+.2f}%", sig, color, desc, "Momentum")

    def _macd_signal(self, ind: IndicatorResult) -> IndicatorSignal:
        macd = ind.macd
        hist = ind.macd_hist
        if macd > ind.macd_signal and hist > 0:
            sig, color, desc = "BULLISH", COLOR_BULLISH, "MACD above signal line — upward momentum"
        elif macd < ind.macd_signal and hist < 0:
            sig, color, desc = "BEARISH", COLOR_BEARISH, "MACD below signal line — downward momentum"
        else:
            sig, color, desc = "NEUTRAL", COLOR_NEUTRAL, "MACD near signal line"
        return IndicatorSignal("MACD", macd, f"{macd:.4f}", sig, color, desc, "Trend")

    def _ema_trend_signal(self, ind: IndicatorResult) -> IndicatorSignal:
        """Price vs EMA-20/50/200 alignment."""
        price = ind.close_prices[-1] if ind.close_prices else 0.0
        bullish_count = sum([
            price > ind.ema_20,
            price > ind.ema_50,
            price > ind.ema_200,
            ind.ema_20 > ind.ema_50,
            ind.ema_50 > ind.ema_200,
        ])
        if bullish_count >= 4:
            sig, color, desc = "BULLISH", COLOR_BULLISH, f"Price above EMA-20/50/200 — strong uptrend"
        elif bullish_count <= 1:
            sig, color, desc = "BEARISH", COLOR_BEARISH, f"Price below EMAs — downtrend"
        else:
            sig, color, desc = "NEUTRAL", COLOR_NEUTRAL, f"Mixed EMA signals ({bullish_count}/5 bullish)"
        return IndicatorSignal(
            "EMA Trend", price, f"EMA20={ind.ema_20:.2f} / EMA50={ind.ema_50:.2f} / EMA200={ind.ema_200:.2f}",
            sig, color, desc, "Trend"
        )

    def _sma_trend_signal(self, ind: IndicatorResult) -> IndicatorSignal:
        """Price vs SMA-20/50 alignment."""
        price = ind.close_prices[-1] if ind.close_prices else 0.0
        if price > ind.sma_20 > ind.sma_50:
            sig, color, desc = "BULLISH", COLOR_BULLISH, "Price > SMA20 > SMA50"
        elif price < ind.sma_20 < ind.sma_50:
            sig, color, desc = "BEARISH", COLOR_BEARISH, "Price < SMA20 < SMA50"
        else:
            sig, color, desc = "NEUTRAL", COLOR_NEUTRAL, "Mixed SMA alignment"
        return IndicatorSignal("SMA Trend", price, f"SMA20={ind.sma_20:.2f} / SMA50={ind.sma_50:.2f}", sig, color, desc, "Trend")

    def _adx_signal(self, ind: IndicatorResult) -> IndicatorSignal:
        adx = ind.adx
        pos = ind.adx_pos
        neg = ind.adx_neg
        if adx > 25 and pos > neg:
            sig, color, desc = "BULLISH", COLOR_BULLISH, f"Strong uptrend (ADX={adx:.1f}, +DI>{'-'}DI)"
        elif adx > 25 and neg > pos:
            sig, color, desc = "BEARISH", COLOR_BEARISH, f"Strong downtrend (ADX={adx:.1f}, -DI>+DI)"
        else:
            sig, color, desc = "NEUTRAL", COLOR_NEUTRAL, f"Weak/no trend (ADX={adx:.1f} < 25)"
        return IndicatorSignal("ADX", adx, f"{adx:.1f}", sig, color, desc, "Trend")

    def _cci_signal(self, ind: IndicatorResult) -> IndicatorSignal:
        v = ind.cci
        if v > 100:
            sig, color, desc = "BULLISH", COLOR_BULLISH, f"CCI={v:.1f} — overbought, bullish momentum"
        elif v < -100:
            sig, color, desc = "BEARISH", COLOR_BEARISH, f"CCI={v:.1f} — oversold, bearish pressure"
        else:
            sig, color, desc = "NEUTRAL", COLOR_NEUTRAL, f"CCI in neutral range ({v:.1f})"
        return IndicatorSignal("CCI", v, f"{v:.1f}", sig, color, desc, "Trend")

    def _golden_death_cross_signal(self, ind: IndicatorResult) -> IndicatorSignal:
        if ind.golden_cross:
            sig, color, desc = "BULLISH", COLOR_BULLISH, "Golden Cross: EMA50 crossed above EMA200 recently"
            val = 1.0
        elif ind.death_cross:
            sig, color, desc = "BEARISH", COLOR_BEARISH, "Death Cross: EMA50 crossed below EMA200 recently"
            val = -1.0
        else:
            ema_diff = ind.ema_50 - ind.ema_200
            val = ema_diff
            if ema_diff > 0:
                sig, color, desc = "BULLISH", COLOR_BULLISH, f"EMA50 above EMA200 (+{ema_diff:.2f})"
            elif ema_diff < 0:
                sig, color, desc = "BEARISH", COLOR_BEARISH, f"EMA50 below EMA200 ({ema_diff:.2f})"
            else:
                sig, color, desc = "NEUTRAL", COLOR_NEUTRAL, "EMA50 ≈ EMA200"
        cross_str = "Golden Cross" if ind.golden_cross else "Death Cross" if ind.death_cross else "No Cross"
        return IndicatorSignal("Golden/Death Cross", val, cross_str, sig, color, desc, "Trend")

    def _bb_signal(self, ind: IndicatorResult) -> IndicatorSignal:
        pct = ind.bb_percent
        if pct < 0.2:
            sig, color, desc = "BULLISH", COLOR_BULLISH, f"Price near lower band (%B={pct:.2f}) — potential bounce"
        elif pct > 0.8:
            sig, color, desc = "BEARISH", COLOR_BEARISH, f"Price near upper band (%B={pct:.2f}) — potential reversal"
        else:
            sig, color, desc = "NEUTRAL", COLOR_NEUTRAL, f"Price within Bollinger Bands (%B={pct:.2f})"
        return IndicatorSignal("Bollinger Bands", pct, f"%B={pct:.2f}", sig, color, desc, "Volatility")

    def _atr_signal(self, ind: IndicatorResult) -> IndicatorSignal:
        atr = ind.atr
        price = ind.close_prices[-1] if ind.close_prices else 1.0
        atr_pct = (atr / price * 100) if price > 0 else 0.0
        if atr_pct > 3:
            sig, color, desc = "BEARISH", COLOR_BEARISH, f"High volatility: ATR={atr:.2f} ({atr_pct:.1f}% of price)"
        elif atr_pct > 1.5:
            sig, color, desc = "NEUTRAL", COLOR_NEUTRAL, f"Moderate volatility: ATR={atr:.2f} ({atr_pct:.1f}%)"
        else:
            sig, color, desc = "BULLISH", COLOR_BULLISH, f"Low volatility: ATR={atr:.2f} ({atr_pct:.1f}%) — stable"
        return IndicatorSignal("ATR", atr, f"{atr:.4f}", sig, color, desc, "Volatility")

    def _volatility_signal(self, ind: IndicatorResult) -> IndicatorSignal:
        v = ind.volatility_30d * 100  # annualised %
        if v > 40:
            sig, color, desc = "BEARISH", COLOR_BEARISH, f"Very high annualised volatility: {v:.1f}%"
        elif v > 25:
            sig, color, desc = "NEUTRAL", COLOR_NEUTRAL, f"Moderate annualised volatility: {v:.1f}%"
        else:
            sig, color, desc = "BULLISH", COLOR_BULLISH, f"Low annualised volatility: {v:.1f}% — stability"
        return IndicatorSignal("Volatility (30d)", v, f"{v:.1f}% ann.", sig, color, desc, "Volatility")

    def _mfi_signal(self, ind: IndicatorResult) -> IndicatorSignal:
        v = ind.mfi
        if v < 20:
            sig, color, desc = "BULLISH", COLOR_BULLISH, f"MFI={v:.1f} — Oversold with smart money inflow"
        elif v > 80:
            sig, color, desc = "BEARISH", COLOR_BEARISH, f"MFI={v:.1f} — Overbought, possible distribution"
        else:
            sig, color, desc = "NEUTRAL", COLOR_NEUTRAL, f"MFI={v:.1f} — Normal money flow"
        return IndicatorSignal("MFI", v, f"{v:.1f}", sig, color, desc, "Volume")

    def _vwap_signal(self, ind: IndicatorResult) -> IndicatorSignal:
        price = ind.close_prices[-1] if ind.close_prices else 0.0
        vwap = ind.vwap
        diff_pct = ((price - vwap) / vwap * 100) if vwap > 0 else 0.0
        if price > vwap:
            sig, color, desc = "BULLISH", COLOR_BULLISH, f"Price ({price:.2f}) above VWAP ({vwap:.2f}) +{diff_pct:.1f}%"
        elif price < vwap:
            sig, color, desc = "BEARISH", COLOR_BEARISH, f"Price ({price:.2f}) below VWAP ({vwap:.2f}) {diff_pct:.1f}%"
        else:
            sig, color, desc = "NEUTRAL", COLOR_NEUTRAL, "Price at VWAP"
        return IndicatorSignal("VWAP", vwap, f"{vwap:.2f}", sig, color, desc, "Volume")

    def _obv_signal(self, ind: IndicatorResult) -> IndicatorSignal:
        obv = ind.obv
        if obv > 0:
            sig, color, desc = "BULLISH", COLOR_BULLISH, f"Positive OBV — buying pressure ({obv:,.0f})"
        elif obv < 0:
            sig, color, desc = "BEARISH", COLOR_BEARISH, f"Negative OBV — selling pressure ({obv:,.0f})"
        else:
            sig, color, desc = "NEUTRAL", COLOR_NEUTRAL, "OBV flat — no clear volume pressure"
        return IndicatorSignal("OBV", obv, f"{obv:,.0f}", sig, color, desc, "Volume")

    def _support_resistance_signal(self, ind: IndicatorResult) -> IndicatorSignal:
        price = ind.close_prices[-1] if ind.close_prices else 0.0
        support = ind.support
        resistance = ind.resistance
        if support > 0 and resistance > 0:
            sr_range = resistance - support
            position = ((price - support) / sr_range) if sr_range > 0 else 0.5
            if position < 0.3:
                sig, color, desc = "BULLISH", COLOR_BULLISH, f"Near support (${support:.2f}) — bounce potential"
            elif position > 0.7:
                sig, color, desc = "BEARISH", COLOR_BEARISH, f"Near resistance (${resistance:.2f}) — rejection risk"
            else:
                sig, color, desc = "NEUTRAL", COLOR_NEUTRAL, f"Midrange: S=${support:.2f} R=${resistance:.2f}"
        else:
            sig, color, desc = "NEUTRAL", COLOR_NEUTRAL, "Support/resistance not calculated"
            position = 0.5
        return IndicatorSignal(
            "Support/Resistance", position,
            f"S=${support:.2f} / R=${resistance:.2f}",
            sig, color, desc, "Trend"
        )
