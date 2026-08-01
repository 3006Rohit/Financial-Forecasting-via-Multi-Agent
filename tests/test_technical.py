"""
tests/test_technical.py
==============================================================================
Unit tests for technical indicator calculations.

Tests:
  - All 19 indicators compute without error on synthetic OHLCV data
  - RSI stays within 0-100
  - Bollinger Bands maintain upper > middle > lower
  - Golden/Death Cross logic
  - Signal generation
==============================================================================
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta

from technical.indicators import TechnicalIndicators, IndicatorResult
from technical.signals import SignalGenerator


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def synthetic_ohlcv() -> pd.DataFrame:
    """Generate 300 rows of realistic synthetic OHLCV data."""
    np.random.seed(42)
    dates = pd.date_range(start="2024-01-01", periods=300, freq="D")
    
    # Random walk for Close
    returns = np.random.normal(0.001, 0.02, 300)
    close = 100.0 * np.exp(np.cumsum(returns))
    
    # Derive OHLV from close
    high = close * (1 + np.abs(np.random.normal(0, 0.01, 300)))
    low = close * (1 - np.abs(np.random.normal(0, 0.01, 300)))
    open_ = close * (1 + np.random.normal(0, 0.005, 300))
    volume = np.random.randint(1_000_000, 10_000_000, 300).astype(float)
    
    df = pd.DataFrame({
        "Open": open_,
        "High": high,
        "Low": low,
        "Close": close,
        "Volume": volume,
    }, index=dates)
    
    return df


@pytest.fixture
def minimal_ohlcv() -> pd.DataFrame:
    """Minimal data (50 rows) to test edge cases."""
    np.random.seed(0)
    dates = pd.date_range(start="2024-01-01", periods=50, freq="D")
    close = 50.0 + np.cumsum(np.random.normal(0, 1, 50))
    df = pd.DataFrame({
        "Open": close * 0.99,
        "High": close * 1.02,
        "Low": close * 0.98,
        "Close": close,
        "Volume": np.ones(50) * 1_000_000,
    }, index=dates)
    return df


# ── Indicator Calculation Tests ────────────────────────────────────────────────

class TestTechnicalIndicators:
    
    def test_calculate_returns_indicator_result(self, synthetic_ohlcv):
        """TechnicalIndicators.calculate returns an IndicatorResult."""
        calc = TechnicalIndicators()
        result = calc.calculate(synthetic_ohlcv, "TEST")
        assert isinstance(result, IndicatorResult)

    def test_no_error_on_full_data(self, synthetic_ohlcv):
        """No error should occur with 300 rows."""
        calc = TechnicalIndicators()
        result = calc.calculate(synthetic_ohlcv, "TEST")
        assert result.error is None

    def test_rsi_in_range(self, synthetic_ohlcv):
        """RSI must be between 0 and 100."""
        result = TechnicalIndicators().calculate(synthetic_ohlcv, "TEST")
        assert 0.0 <= result.rsi <= 100.0

    def test_stochastic_in_range(self, synthetic_ohlcv):
        """Stochastic %K and %D must be between 0 and 100."""
        result = TechnicalIndicators().calculate(synthetic_ohlcv, "TEST")
        assert 0.0 <= result.stoch_k <= 100.0
        assert 0.0 <= result.stoch_d <= 100.0

    def test_bollinger_bands_ordering(self, synthetic_ohlcv):
        """Upper band must be above middle, middle above lower."""
        result = TechnicalIndicators().calculate(synthetic_ohlcv, "TEST")
        assert result.bb_upper >= result.bb_middle >= result.bb_lower

    def test_ema_values_positive(self, synthetic_ohlcv):
        """EMA values must be positive for positive price data."""
        result = TechnicalIndicators().calculate(synthetic_ohlcv, "TEST")
        assert result.ema_20 > 0
        assert result.ema_50 > 0
        assert result.ema_200 > 0

    def test_atr_positive(self, synthetic_ohlcv):
        """ATR must be non-negative."""
        result = TechnicalIndicators().calculate(synthetic_ohlcv, "TEST")
        assert result.atr >= 0

    def test_adx_in_range(self, synthetic_ohlcv):
        """ADX must be between 0 and 100."""
        result = TechnicalIndicators().calculate(synthetic_ohlcv, "TEST")
        assert 0.0 <= result.adx <= 100.0

    def test_mfi_in_range(self, synthetic_ohlcv):
        """MFI must be between 0 and 100."""
        result = TechnicalIndicators().calculate(synthetic_ohlcv, "TEST")
        assert 0.0 <= result.mfi <= 100.0

    def test_support_below_resistance(self, synthetic_ohlcv):
        """Support level must be below resistance level."""
        result = TechnicalIndicators().calculate(synthetic_ohlcv, "TEST")
        if result.support > 0 and result.resistance > 0:
            assert result.support < result.resistance

    def test_golden_cross_and_death_cross_mutually_exclusive(self, synthetic_ohlcv):
        """Golden cross and death cross cannot both be True."""
        result = TechnicalIndicators().calculate(synthetic_ohlcv, "TEST")
        assert not (result.golden_cross and result.death_cross)

    def test_empty_dataframe_returns_error(self):
        """Empty DataFrame should return an error in the result."""
        calc = TechnicalIndicators()
        result = calc.calculate(pd.DataFrame(), "TEST")
        assert result.error is not None

    def test_minimal_data_does_not_crash(self, minimal_ohlcv):
        """Should not raise exceptions with minimal data."""
        calc = TechnicalIndicators()
        result = calc.calculate(minimal_ohlcv, "TEST")
        # May have error message but should not raise
        assert isinstance(result, IndicatorResult)

    def test_close_prices_populated(self, synthetic_ohlcv):
        """close_prices list should be populated."""
        result = TechnicalIndicators().calculate(synthetic_ohlcv, "TEST")
        assert len(result.close_prices) > 0

    def test_to_llm_context_keys(self, synthetic_ohlcv):
        """to_llm_context must contain all required keys."""
        result = TechnicalIndicators().calculate(synthetic_ohlcv, "TEST")
        ctx = result.to_llm_context()
        required = ["RSI", "MACD", "EMA_20", "EMA_50", "EMA_200", "ADX", "ATR",
                    "BB_Upper", "BB_Lower", "CCI", "OBV", "MFI", "VWAP"]
        for key in required:
            assert key in ctx, f"Missing key: {key}"


# ── Signal Generation Tests ────────────────────────────────────────────────────

class TestSignalGenerator:

    def test_generate_returns_signals(self, synthetic_ohlcv):
        """SignalGenerator should return a non-empty list of signals."""
        result = TechnicalIndicators().calculate(synthetic_ohlcv, "TEST")
        signals = SignalGenerator().generate(result)
        assert len(signals) > 0

    def test_all_signals_have_required_fields(self, synthetic_ohlcv):
        """All signals must have name, value, signal, color, description, category."""
        result = TechnicalIndicators().calculate(synthetic_ohlcv, "TEST")
        signals = SignalGenerator().generate(result)
        for sig in signals:
            assert sig.name
            assert sig.signal in ("BULLISH", "BEARISH", "NEUTRAL")
            assert sig.color.startswith("#")
            assert sig.category

    def test_aggregate_score_in_range(self, synthetic_ohlcv):
        """Aggregate score must be between 0 and 100."""
        result = TechnicalIndicators().calculate(synthetic_ohlcv, "TEST")
        signals = SignalGenerator().generate(result)
        score, overall = SignalGenerator().aggregate_score(signals)
        assert 0.0 <= score <= 100.0
        assert overall in ("BULLISH", "BEARISH", "NEUTRAL")

    def test_signals_to_dict(self, synthetic_ohlcv):
        """signals_to_dict should return a dict keyed by signal name."""
        result = TechnicalIndicators().calculate(synthetic_ohlcv, "TEST")
        signals = SignalGenerator().generate(result)
        d = SignalGenerator().signals_to_dict(signals)
        assert isinstance(d, dict)
        for k, v in d.items():
            assert "signal" in v
            assert "value" in v
