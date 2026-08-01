"""
technical/indicators.py
==============================================================================
Comprehensive technical analysis — 19 indicators calculated from OHLCV data.

All 19 Indicators:
  RSI, MACD, EMA(20/50/200), SMA(20/50/200), ATR, ADX, VWAP,
  Bollinger Bands, CCI, OBV, MFI, Stochastic Oscillator,
  Momentum, Volatility, Golden Cross, Death Cross, Support, Resistance

Uses the `ta` library (Technical Analysis Library in Python).
==============================================================================
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import ta
from ta.momentum import RSIIndicator, StochasticOscillator, ROCIndicator
from ta.trend import (
    MACD as MACDIndicator,
    EMAIndicator,
    SMAIndicator,
    ADXIndicator,
    CCIIndicator,
)
from ta.volatility import BollingerBands, AverageTrueRange
from ta.volume import OnBalanceVolumeIndicator, MFIIndicator

from utils.helpers import safe_float, utc_now_str
from utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class IndicatorResult:
    """
    Container for all calculated technical indicator values.
    Each field corresponds to one computed indicator.
    """
    ticker: str = ""

    # ── Momentum ───────────────────────────────────────────────────────────────
    rsi: float = 0.0                    # 0–100
    stoch_k: float = 0.0               # %K line (0–100)
    stoch_d: float = 0.0               # %D line (0–100)
    momentum: float = 0.0              # Rate of Change (%)
    roc: float = 0.0                   # Rate of Change

    # ── Trend ─────────────────────────────────────────────────────────────────
    macd: float = 0.0                  # MACD line
    macd_signal: float = 0.0           # Signal line
    macd_hist: float = 0.0             # Histogram
    ema_20: float = 0.0
    ema_50: float = 0.0
    ema_200: float = 0.0
    sma_20: float = 0.0
    sma_50: float = 0.0
    sma_200: float = 0.0
    adx: float = 0.0                   # 0–100 (trend strength)
    adx_pos: float = 0.0               # +DI
    adx_neg: float = 0.0               # -DI
    cci: float = 0.0                   # Commodity Channel Index

    # ── Volatility ────────────────────────────────────────────────────────────
    atr: float = 0.0                   # Average True Range
    bb_upper: float = 0.0              # Bollinger Band Upper
    bb_middle: float = 0.0             # Bollinger Band Middle
    bb_lower: float = 0.0             # Bollinger Band Lower
    bb_bandwidth: float = 0.0          # Band Width
    bb_percent: float = 0.0            # %B (price position in band)
    volatility_30d: float = 0.0        # 30-day annualised volatility

    # ── Volume ────────────────────────────────────────────────────────────────
    obv: float = 0.0                   # On-Balance Volume
    mfi: float = 0.0                   # Money Flow Index (0–100)
    vwap: float = 0.0                  # Volume Weighted Average Price

    # ── Support / Resistance ──────────────────────────────────────────────────
    support: float = 0.0               # Nearest support level
    resistance: float = 0.0            # Nearest resistance level

    # ── Cross Signals ─────────────────────────────────────────────────────────
    golden_cross: bool = False          # EMA50 crossed above EMA200
    death_cross: bool = False           # EMA50 crossed below EMA200

    # ── Series Data (for charting) ─────────────────────────────────────────────
    close_prices: List[float] = field(default_factory=list)
    dates: List[str] = field(default_factory=list)

    fetched_at: str = field(default_factory=utc_now_str)
    error: Optional[str] = None

    def to_llm_context(self) -> Dict:
        """Return a concise dict for LLM prompt injection."""
        return {
            "RSI": round(self.rsi, 2),
            "MACD": round(self.macd, 4),
            "MACD_Signal": round(self.macd_signal, 4),
            "MACD_Histogram": round(self.macd_hist, 4),
            "EMA_20": round(self.ema_20, 2),
            "EMA_50": round(self.ema_50, 2),
            "EMA_200": round(self.ema_200, 2),
            "SMA_20": round(self.sma_20, 2),
            "SMA_50": round(self.sma_50, 2),
            "SMA_200": round(self.sma_200, 2),
            "ADX": round(self.adx, 2),
            "ATR": round(self.atr, 4),
            "BB_Upper": round(self.bb_upper, 2),
            "BB_Middle": round(self.bb_middle, 2),
            "BB_Lower": round(self.bb_lower, 2),
            "BB_Bandwidth": round(self.bb_bandwidth, 4),
            "BB_Percent": round(self.bb_percent, 4),
            "CCI": round(self.cci, 2),
            "OBV": round(self.obv, 0),
            "MFI": round(self.mfi, 2),
            "VWAP": round(self.vwap, 2),
            "Stochastic_K": round(self.stoch_k, 2),
            "Stochastic_D": round(self.stoch_d, 2),
            "Momentum": round(self.momentum, 4),
            "Volatility_30d_annualised": round(self.volatility_30d, 4),
            "Support": round(self.support, 2),
            "Resistance": round(self.resistance, 2),
            "Golden_Cross": self.golden_cross,
            "Death_Cross": self.death_cross,
        }


class TechnicalIndicators:
    """
    Calculates all 19 technical indicators from an OHLCV DataFrame.

    Minimum data requirement: 200 rows for EMA-200 to be meaningful.
    Falls back gracefully if fewer rows are available.
    """

    MIN_ROWS = 30  # Absolute minimum to compute any indicator

    def calculate(self, ohlcv: pd.DataFrame, ticker: str = "") -> IndicatorResult:
        """
        Compute all indicators from an OHLCV DataFrame.

        Args:
            ohlcv:  DataFrame with columns: Open, High, Low, Close, Volume
                    Index must be DatetimeIndex (as returned by yfinance).
            ticker: Stock symbol for logging.

        Returns:
            IndicatorResult with all computed values.
        """
        result = IndicatorResult(ticker=ticker)

        if ohlcv is None or ohlcv.empty:
            result.error = "Empty OHLCV data"
            logger.warning("Cannot compute indicators: empty OHLCV for {}", ticker)
            return result

        if len(ohlcv) < self.MIN_ROWS:
            result.error = f"Insufficient data: {len(ohlcv)} rows (need ≥ {self.MIN_ROWS})"
            logger.warning("Insufficient OHLCV rows for {}: {}", ticker, len(ohlcv))
            return result

        logger.info("Calculating {} indicators for {} ({} rows)", 19, ticker, len(ohlcv))

        df = ohlcv.copy()
        # Normalise column names
        df.columns = [c.capitalize() for c in df.columns]

        close = df["Close"]
        high = df["High"]
        low = df["Low"]
        volume = df["Volume"]

        try:
            result = self._calc_momentum(result, close, high, low)
            result = self._calc_trend(result, close, high, low)
            result = self._calc_volatility(result, close, high, low)
            result = self._calc_volume(result, close, high, low, volume)
            result = self._calc_support_resistance(result, close, high, low)
            result = self._calc_vwap(result, df)
            result = self._calc_cross_signals(result, close)

            # Store series for charting
            result.close_prices = close.tolist()
            result.dates = [str(d.date()) if hasattr(d, 'date') else str(d)
                            for d in df.index.tolist()]

            logger.info("✓ All indicators calculated for {}", ticker)

        except Exception as exc:
            logger.error("Indicator calculation error for {}: {}", ticker, exc)
            result.error = str(exc)

        return result

    # ── Momentum Indicators ────────────────────────────────────────────────────

    def _calc_momentum(
        self, result: IndicatorResult, close: pd.Series, high: pd.Series, low: pd.Series
    ) -> IndicatorResult:
        """RSI, Stochastic Oscillator, Momentum/ROC."""
        # RSI (14-period)
        rsi_ind = RSIIndicator(close=close, window=14, fillna=True)
        result.rsi = safe_float(rsi_ind.rsi().iloc[-1])

        # Stochastic Oscillator
        stoch = StochasticOscillator(high=high, low=low, close=close, window=14, smooth_window=3, fillna=True)
        result.stoch_k = safe_float(stoch.stoch().iloc[-1])
        result.stoch_d = safe_float(stoch.stoch_signal().iloc[-1])

        # Rate of Change (10-period momentum)
        roc_ind = ROCIndicator(close=close, window=10, fillna=True)
        result.roc = safe_float(roc_ind.roc().iloc[-1])
        result.momentum = result.roc  # Alias

        return result

    # ── Trend Indicators ───────────────────────────────────────────────────────

    def _calc_trend(
        self, result: IndicatorResult, close: pd.Series, high: pd.Series, low: pd.Series
    ) -> IndicatorResult:
        """MACD, EMAs, SMAs, ADX, CCI."""
        # MACD (12, 26, 9)
        macd_ind = MACDIndicator(close=close, window_slow=26, window_fast=12, window_sign=9, fillna=True)
        result.macd = safe_float(macd_ind.macd().iloc[-1])
        result.macd_signal = safe_float(macd_ind.macd_signal().iloc[-1])
        result.macd_hist = safe_float(macd_ind.macd_diff().iloc[-1])

        # EMAs
        result.ema_20 = safe_float(EMAIndicator(close=close, window=20, fillna=True).ema_indicator().iloc[-1])
        result.ema_50 = safe_float(EMAIndicator(close=close, window=50, fillna=True).ema_indicator().iloc[-1])
        result.ema_200 = safe_float(EMAIndicator(close=close, window=min(200, len(close)), fillna=True).ema_indicator().iloc[-1])

        # SMAs
        result.sma_20 = safe_float(SMAIndicator(close=close, window=20, fillna=True).sma_indicator().iloc[-1])
        result.sma_50 = safe_float(SMAIndicator(close=close, window=50, fillna=True).sma_indicator().iloc[-1])
        result.sma_200 = safe_float(SMAIndicator(close=close, window=min(200, len(close)), fillna=True).sma_indicator().iloc[-1])

        # ADX (14-period)
        adx_ind = ADXIndicator(high=high, low=low, close=close, window=14, fillna=True)
        result.adx = safe_float(adx_ind.adx().iloc[-1])
        result.adx_pos = safe_float(adx_ind.adx_pos().iloc[-1])
        result.adx_neg = safe_float(adx_ind.adx_neg().iloc[-1])

        # CCI (20-period)
        cci_ind = CCIIndicator(high=high, low=low, close=close, window=20, constant=0.015, fillna=True)
        result.cci = safe_float(cci_ind.cci().iloc[-1])

        return result

    # ── Volatility Indicators ──────────────────────────────────────────────────

    def _calc_volatility(
        self, result: IndicatorResult, close: pd.Series, high: pd.Series, low: pd.Series
    ) -> IndicatorResult:
        """ATR, Bollinger Bands, Historical Volatility."""
        # ATR (14-period)
        atr_ind = AverageTrueRange(high=high, low=low, close=close, window=14, fillna=True)
        result.atr = safe_float(atr_ind.average_true_range().iloc[-1])

        # Bollinger Bands (20-period, 2 std dev)
        bb_ind = BollingerBands(close=close, window=20, window_dev=2, fillna=True)
        result.bb_upper = safe_float(bb_ind.bollinger_hband().iloc[-1])
        result.bb_middle = safe_float(bb_ind.bollinger_mavg().iloc[-1])
        result.bb_lower = safe_float(bb_ind.bollinger_lband().iloc[-1])
        result.bb_bandwidth = safe_float(bb_ind.bollinger_wband().iloc[-1])
        result.bb_percent = safe_float(bb_ind.bollinger_pband().iloc[-1])

        # Historical Volatility (30-day annualised)
        log_returns = np.log(close / close.shift(1)).dropna()
        if len(log_returns) >= 30:
            result.volatility_30d = safe_float(log_returns.rolling(30).std().iloc[-1] * np.sqrt(252))

        return result

    # ── Volume Indicators ──────────────────────────────────────────────────────

    def _calc_volume(
        self,
        result: IndicatorResult,
        close: pd.Series,
        high: pd.Series,
        low: pd.Series,
        volume: pd.Series,
    ) -> IndicatorResult:
        """OBV and MFI."""
        # On-Balance Volume
        obv_ind = OnBalanceVolumeIndicator(close=close, volume=volume, fillna=True)
        result.obv = safe_float(obv_ind.on_balance_volume().iloc[-1])

        # Money Flow Index (14-period)
        if len(close) >= 14:
            mfi_ind = MFIIndicator(high=high, low=low, close=close, volume=volume, window=14, fillna=True)
            result.mfi = safe_float(mfi_ind.money_flow_index().iloc[-1])

        return result

    # ── VWAP ──────────────────────────────────────────────────────────────────

    def _calc_vwap(self, result: IndicatorResult, df: pd.DataFrame) -> IndicatorResult:
        """
        VWAP = sum(typical_price * volume) / sum(volume)
        Calculated over the most recent 20 sessions (rolling).
        """
        typical_price = (df["High"] + df["Low"] + df["Close"]) / 3
        window = min(20, len(df))
        vwap_series = (typical_price * df["Volume"]).rolling(window).sum() / df["Volume"].rolling(window).sum()
        result.vwap = safe_float(vwap_series.iloc[-1])
        return result

    # ── Support / Resistance ───────────────────────────────────────────────────

    def _calc_support_resistance(
        self, result: IndicatorResult, close: pd.Series, high: pd.Series, low: pd.Series
    ) -> IndicatorResult:
        """
        Identify nearest support and resistance using local extrema (pivot points).
        Support  = highest local low below current price
        Resistance = lowest local high above current price
        """
        current_price = safe_float(close.iloc[-1])
        window = min(20, len(close) // 3)

        # Local minima and maxima
        lows = low.rolling(window=window, center=True).min()
        highs = high.rolling(window=window, center=True).max()

        # Filter pivot lows below current price → support candidates
        support_levels = lows[lows < current_price].dropna()
        result.support = safe_float(support_levels.iloc[-1]) if not support_levels.empty else safe_float(low.rolling(50).min().iloc[-1])

        # Filter pivot highs above current price → resistance candidates
        resistance_levels = highs[highs > current_price].dropna()
        result.resistance = safe_float(resistance_levels.iloc[-1]) if not resistance_levels.empty else safe_float(high.rolling(50).max().iloc[-1])

        return result

    # ── Cross Signals ──────────────────────────────────────────────────────────

    def _calc_cross_signals(self, result: IndicatorResult, close: pd.Series) -> IndicatorResult:
        """
        Detect Golden Cross (EMA50 > EMA200) and Death Cross (EMA50 < EMA200).
        Also checks if the cross happened within the last 30 sessions.
        """
        n = len(close)
        if n < 200:
            return result

        ema50 = EMAIndicator(close=close, window=50, fillna=True).ema_indicator()
        ema200 = EMAIndicator(close=close, window=200, fillna=True).ema_indicator()

        # Current state
        currently_above = ema50.iloc[-1] > ema200.iloc[-1]

        # Check if a cross occurred in the last 30 sessions
        lookback = min(30, n - 1)
        cross_window_50 = ema50.iloc[-lookback:]
        cross_window_200 = ema200.iloc[-lookback:]
        above_prev = cross_window_50.iloc[0] > cross_window_200.iloc[0]

        if currently_above and not above_prev:
            result.golden_cross = True
        elif not currently_above and above_prev:
            result.death_cross = True

        return result
