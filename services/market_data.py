"""
services/market_data.py
==============================================================================
Market data collection service.

Primary source: yfinance (free, no API key required)
Fallback:       Alpha Vantage (requires API key in .env)

Returns typed dataclasses for clean downstream use.
==============================================================================
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple

import pandas as pd
import yfinance as yf
import requests

from config.config import settings
from utils.cache import cached
from utils.helpers import safe_float, safe_int, safe_str, with_retry, utc_now_str
from utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class MarketData:
    """
    Structured container for all market data collected for a ticker.
    """
    ticker: str
    company_name: str = "N/A"
    current_price: float = 0.0
    previous_close: float = 0.0
    open_price: float = 0.0
    day_high: float = 0.0
    day_low: float = 0.0
    week_52_high: float = 0.0
    week_52_low: float = 0.0
    volume: int = 0
    avg_volume: int = 0
    market_cap: float = 0.0
    shares_outstanding: float = 0.0
    float_shares: float = 0.0
    currency: str = "USD"
    exchange: str = "N/A"
    sector: str = "N/A"
    industry: str = "N/A"
    country: str = "N/A"
    website: str = "N/A"
    description: str = "N/A"
    price_change: float = 0.0
    price_change_pct: float = 0.0

    # Historical OHLCV data (last N days)
    ohlcv: pd.DataFrame = field(default_factory=pd.DataFrame)

    # Intraday / recent data
    intraday: pd.DataFrame = field(default_factory=pd.DataFrame)

    fetched_at: str = field(default_factory=utc_now_str)
    source: str = "yfinance"
    error: Optional[str] = None


class MarketDataService:
    """
    Fetches OHLCV and company overview data from Yahoo Finance (primary)
    and Alpha Vantage (fallback).
    """

    ALPHA_VANTAGE_BASE = "https://www.alphavantage.co/query"

    def __init__(self) -> None:
        self.has_alpha_vantage = settings.has_alpha_vantage
        logger.info(
            "MarketDataService initialised | Alpha Vantage: {}",
            "✓" if self.has_alpha_vantage else "✗ (using yfinance only)",
        )

    @cached(ttl=300)
    @with_retry(max_attempts=3, min_wait=1.0, max_wait=8.0)
    def get_market_data(
        self,
        ticker: str,
        days: int = None,
    ) -> MarketData:
        """
        Fetch complete market data for a stock ticker.

        Args:
            ticker: Stock symbol (e.g., "AAPL", "TSLA")
            days:   Number of days of OHLCV history to fetch.

        Returns:
            MarketData dataclass populated with all available fields.
        """
        days = days or settings.price_history_days
        ticker = ticker.upper().strip()
        logger.info("Fetching market data for {} (last {} days)", ticker, days)

        data = self._fetch_yfinance(ticker, days)

        # Fall back to Alpha Vantage if yfinance returns no price
        if data.current_price == 0.0 and self.has_alpha_vantage:
            logger.warning("yfinance returned no price for {}. Trying Alpha Vantage.", ticker)
            data = self._fetch_alpha_vantage(ticker, data)

        if data.current_price == 0.0:
            logger.error("Could not fetch price for {} from any source.", ticker)
            data.error = "No price data available from any source."

        return data

    # ── yfinance Implementation ────────────────────────────────────────────────

    def _fetch_yfinance(self, ticker: str, days: int) -> MarketData:
        """Fetch data from Yahoo Finance via yfinance library."""
        try:
            yf_ticker = yf.Ticker(ticker)
            info = yf_ticker.info or {}

            # OHLCV history
            end_date = datetime.utcnow()
            start_date = end_date - timedelta(days=days)
            hist = yf_ticker.history(start=start_date, end=end_date, auto_adjust=True)

            if hist.empty:
                logger.warning("No OHLCV history returned by yfinance for {}", ticker)

            # Current price: prioritise currentPrice → regularMarketPrice → last close
            current_price = safe_float(
                info.get("currentPrice")
                or info.get("regularMarketPrice")
                or (hist["Close"].iloc[-1] if not hist.empty else 0)
            )
            previous_close = safe_float(
                info.get("previousClose")
                or info.get("regularMarketPreviousClose")
                or (hist["Close"].iloc[-2] if len(hist) > 1 else current_price)
            )
            price_change = current_price - previous_close
            price_change_pct = (price_change / previous_close * 100) if previous_close else 0.0

            data = MarketData(
                ticker=ticker,
                company_name=safe_str(info.get("longName") or info.get("shortName"), ticker),
                current_price=current_price,
                previous_close=previous_close,
                open_price=safe_float(info.get("open") or info.get("regularMarketOpen")),
                day_high=safe_float(info.get("dayHigh") or info.get("regularMarketDayHigh")),
                day_low=safe_float(info.get("dayLow") or info.get("regularMarketDayLow")),
                week_52_high=safe_float(info.get("fiftyTwoWeekHigh")),
                week_52_low=safe_float(info.get("fiftyTwoWeekLow")),
                volume=safe_int(info.get("volume") or info.get("regularMarketVolume")),
                avg_volume=safe_int(info.get("averageVolume")),
                market_cap=safe_float(info.get("marketCap")),
                shares_outstanding=safe_float(info.get("sharesOutstanding")),
                float_shares=safe_float(info.get("floatShares")),
                currency=safe_str(info.get("currency"), "USD"),
                exchange=safe_str(info.get("exchange")),
                sector=safe_str(info.get("sector")),
                industry=safe_str(info.get("industry")),
                country=safe_str(info.get("country")),
                website=safe_str(info.get("website")),
                description=safe_str(info.get("longBusinessSummary"), "No description available."),
                price_change=round(price_change, 4),
                price_change_pct=round(price_change_pct, 4),
                ohlcv=hist,
                source="yfinance",
            )
            logger.info(
                "✓ yfinance | {} | price=${:.2f} | change={:+.2f}%",
                ticker,
                current_price,
                price_change_pct,
            )
            return data

        except Exception as exc:
            logger.error("yfinance error for {}: {}", ticker, exc)
            return MarketData(ticker=ticker, error=str(exc))

    # ── Alpha Vantage Fallback ─────────────────────────────────────────────────

    def _fetch_alpha_vantage(self, ticker: str, existing: MarketData) -> MarketData:
        """Supplement or replace data using Alpha Vantage API."""
        if not self.has_alpha_vantage:
            return existing
        try:
            params = {
                "function": "GLOBAL_QUOTE",
                "symbol": ticker,
                "apikey": settings.alpha_vantage_api_key,
            }
            resp = requests.get(self.ALPHA_VANTAGE_BASE, params=params, timeout=10)
            resp.raise_for_status()
            quote = resp.json().get("Global Quote", {})

            if not quote:
                logger.warning("Alpha Vantage returned empty quote for {}", ticker)
                return existing

            existing.current_price = safe_float(quote.get("05. price"))
            existing.previous_close = safe_float(quote.get("08. previous close"))
            existing.price_change = safe_float(quote.get("09. change"))
            existing.price_change_pct = safe_float(
                str(quote.get("10. change percent", "0")).replace("%", "")
            )
            existing.volume = safe_int(quote.get("06. volume"))
            existing.source = "alpha_vantage"
            logger.info(
                "✓ Alpha Vantage fallback | {} | price=${:.2f}", ticker, existing.current_price
            )
        except Exception as exc:
            logger.error("Alpha Vantage error for {}: {}", ticker, exc)
        return existing

    def get_ohlcv(self, ticker: str, days: int = None) -> pd.DataFrame:
        """
        Convenience method: return only the OHLCV DataFrame.

        Args:
            ticker: Stock symbol.
            days:   Number of trading days of history.

        Returns:
            DataFrame with columns: Open, High, Low, Close, Volume
        """
        data = self.get_market_data(ticker, days)
        return data.ohlcv

    def get_current_price(self, ticker: str) -> float:
        """Return the current price for a ticker."""
        data = self.get_market_data(ticker)
        return data.current_price
