"""
services/fundamentals.py
==============================================================================
Company fundamentals collection service.

Fetches all key financial metrics from Yahoo Finance (primary)
and Alpha Vantage (fallback).

Covers:
  Revenue, Net Income, EPS, PE, PEG, PB, ROE, ROA, Margins,
  Debt ratios, Cash Flow, Dividends, Beta, Book Value, Enterprise Value
==============================================================================
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import yfinance as yf
import requests

from config.config import settings
from utils.cache import cached
from utils.helpers import safe_float, safe_int, safe_str, with_retry, utc_now_str
from utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class CompanyFundamentals:
    """
    Container for all fundamental financial metrics.
    All monetary values in USD (or as reported).
    """
    ticker: str

    # ── Valuation ───────────────────────────────────────────────────────────
    market_cap: float = 0.0
    enterprise_value: float = 0.0
    pe_ratio: float = 0.0
    forward_pe: float = 0.0
    peg_ratio: float = 0.0
    pb_ratio: float = 0.0
    ps_ratio: float = 0.0
    ev_ebitda: float = 0.0
    ev_revenue: float = 0.0

    # ── Per-Share Metrics ───────────────────────────────────────────────────
    eps_ttm: float = 0.0
    eps_forward: float = 0.0
    book_value_per_share: float = 0.0
    dividend_yield: float = 0.0
    dividend_rate: float = 0.0
    payout_ratio: float = 0.0
    shares_outstanding: float = 0.0
    beta: float = 0.0

    # ── Income Statement ───────────────────────────────────────────────────
    revenue_ttm: float = 0.0
    revenue_growth_yoy: float = 0.0
    gross_profit: float = 0.0
    ebitda: float = 0.0
    net_income: float = 0.0
    net_income_growth: float = 0.0

    # ── Profitability Margins ──────────────────────────────────────────────
    gross_margin: float = 0.0
    operating_margin: float = 0.0
    profit_margin: float = 0.0
    ebitda_margin: float = 0.0

    # ── Returns ────────────────────────────────────────────────────────────
    roe: float = 0.0     # Return on Equity
    roa: float = 0.0     # Return on Assets
    roic: float = 0.0    # Return on Invested Capital

    # ── Balance Sheet ─────────────────────────────────────────────────────
    total_assets: float = 0.0
    total_debt: float = 0.0
    total_cash: float = 0.0
    net_cash: float = 0.0
    debt_to_equity: float = 0.0
    current_ratio: float = 0.0
    quick_ratio: float = 0.0

    # ── Cash Flow ─────────────────────────────────────────────────────────
    operating_cash_flow: float = 0.0
    free_cash_flow: float = 0.0
    capital_expenditure: float = 0.0
    fcf_yield: float = 0.0

    # ── Metadata ──────────────────────────────────────────────────────────
    fetched_at: str = field(default_factory=utc_now_str)
    source: str = "yfinance"
    error: Optional[str] = None

    def to_summary_dict(self) -> dict:
        """Return a concise dict of the most important metrics for LLM context."""
        return {
            "market_cap": self.market_cap,
            "pe_ratio": self.pe_ratio,
            "peg_ratio": self.peg_ratio,
            "pb_ratio": self.pb_ratio,
            "eps_ttm": self.eps_ttm,
            "revenue_ttm": self.revenue_ttm,
            "revenue_growth_yoy_pct": round(self.revenue_growth_yoy * 100, 2),
            "net_income": self.net_income,
            "profit_margin_pct": round(self.profit_margin * 100, 2),
            "operating_margin_pct": round(self.operating_margin * 100, 2),
            "roe_pct": round(self.roe * 100, 2),
            "roa_pct": round(self.roa * 100, 2),
            "debt_to_equity": self.debt_to_equity,
            "current_ratio": self.current_ratio,
            "free_cash_flow": self.free_cash_flow,
            "dividend_yield_pct": round(self.dividend_yield * 100, 2),
            "beta": self.beta,
            "enterprise_value": self.enterprise_value,
        }


class FundamentalsService:
    """
    Collects fundamental financial data for a stock ticker.
    Primary source: Yahoo Finance via yfinance.
    Optional fallback: Alpha Vantage (if API key provided).
    """

    AV_BASE = "https://www.alphavantage.co/query"

    def __init__(self) -> None:
        self.has_alpha_vantage = settings.has_alpha_vantage
        logger.info(
            "FundamentalsService initialised | Alpha Vantage: {}",
            "✓" if self.has_alpha_vantage else "✗",
        )

    @cached(ttl=600)
    @with_retry(max_attempts=3, min_wait=1.0, max_wait=8.0)
    def get_fundamentals(self, ticker: str) -> CompanyFundamentals:
        """
        Fetch complete fundamentals for a ticker.

        Args:
            ticker: Stock symbol (e.g., "AAPL")

        Returns:
            CompanyFundamentals dataclass.
        """
        ticker = ticker.upper().strip()
        logger.info("Fetching fundamentals for {}", ticker)

        fundamentals = self._fetch_yfinance(ticker)

        # Attempt to fill any zero-valued fields from Alpha Vantage
        if self.has_alpha_vantage:
            fundamentals = self._supplement_alpha_vantage(ticker, fundamentals)

        return fundamentals

    # ── yfinance Implementation ───────────────────────────────────────────────

    def _fetch_yfinance(self, ticker: str) -> CompanyFundamentals:
        """Pull fundamentals from yfinance info + financial statements."""
        try:
            yf_ticker = yf.Ticker(ticker)
            info = yf_ticker.info or {}

            # Free cash flow from cashflow statement
            cf = yf_ticker.cashflow
            fcf = 0.0
            op_cf = 0.0
            capex = 0.0
            if cf is not None and not cf.empty:
                cf_cols = cf.columns.tolist()
                latest_col = cf_cols[0] if cf_cols else None
                if latest_col:
                    _get_cf = lambda row: safe_float(
                        cf.loc[row, latest_col] if row in cf.index else 0
                    )
                    op_cf = _get_cf("Operating Cash Flow")
                    capex = abs(_get_cf("Capital Expenditure"))
                    fcf = op_cf - capex

            market_cap = safe_float(info.get("marketCap"))
            revenue = safe_float(info.get("totalRevenue"))
            fcf_yield = (fcf / market_cap) if market_cap > 0 else 0.0

            f = CompanyFundamentals(
                ticker=ticker,
                # Valuation
                market_cap=market_cap,
                enterprise_value=safe_float(info.get("enterpriseValue")),
                pe_ratio=safe_float(info.get("trailingPE")),
                forward_pe=safe_float(info.get("forwardPE")),
                peg_ratio=safe_float(info.get("pegRatio")),
                pb_ratio=safe_float(info.get("priceToBook")),
                ps_ratio=safe_float(info.get("priceToSalesTrailing12Months")),
                ev_ebitda=safe_float(info.get("enterpriseToEbitda")),
                ev_revenue=safe_float(info.get("enterpriseToRevenue")),
                # Per-Share
                eps_ttm=safe_float(info.get("trailingEps")),
                eps_forward=safe_float(info.get("forwardEps")),
                book_value_per_share=safe_float(info.get("bookValue")),
                dividend_yield=safe_float(info.get("dividendYield")),
                dividend_rate=safe_float(info.get("dividendRate")),
                payout_ratio=safe_float(info.get("payoutRatio")),
                shares_outstanding=safe_float(info.get("sharesOutstanding")),
                beta=safe_float(info.get("beta")),
                # Income
                revenue_ttm=revenue,
                revenue_growth_yoy=safe_float(info.get("revenueGrowth")),
                gross_profit=safe_float(info.get("grossProfits")),
                ebitda=safe_float(info.get("ebitda")),
                net_income=safe_float(info.get("netIncomeToCommon")),
                # Margins
                gross_margin=safe_float(info.get("grossMargins")),
                operating_margin=safe_float(info.get("operatingMargins")),
                profit_margin=safe_float(info.get("profitMargins")),
                ebitda_margin=safe_float(info.get("ebitdaMargins")),
                # Returns
                roe=safe_float(info.get("returnOnEquity")),
                roa=safe_float(info.get("returnOnAssets")),
                # Balance Sheet
                total_assets=safe_float(info.get("totalAssets")),
                total_debt=safe_float(info.get("totalDebt")),
                total_cash=safe_float(info.get("totalCash")),
                net_cash=safe_float(info.get("totalCash")) - safe_float(info.get("totalDebt")),
                debt_to_equity=safe_float(info.get("debtToEquity")),
                current_ratio=safe_float(info.get("currentRatio")),
                quick_ratio=safe_float(info.get("quickRatio")),
                # Cash Flow
                operating_cash_flow=op_cf,
                free_cash_flow=fcf,
                capital_expenditure=capex,
                fcf_yield=fcf_yield,
                source="yfinance",
            )
            logger.info(
                "✓ yfinance fundamentals | {} | PE={:.1f} | ROE={:.1%}",
                ticker,
                f.pe_ratio,
                f.roe,
            )
            return f

        except Exception as exc:
            logger.error("yfinance fundamentals error for {}: {}", ticker, exc)
            return CompanyFundamentals(ticker=ticker, error=str(exc))

    # ── Alpha Vantage Supplement ──────────────────────────────────────────────

    def _supplement_alpha_vantage(
        self, ticker: str, f: CompanyFundamentals
    ) -> CompanyFundamentals:
        """Fill zero-valued fields from Alpha Vantage OVERVIEW endpoint."""
        try:
            resp = requests.get(
                self.AV_BASE,
                params={
                    "function": "OVERVIEW",
                    "symbol": ticker,
                    "apikey": settings.alpha_vantage_api_key,
                },
                timeout=10,
            )
            resp.raise_for_status()
            ov = resp.json()

            if not ov or "Symbol" not in ov:
                return f

            def _fill(attr: str, av_key: str) -> None:
                """Only overwrite if our value is 0."""
                if getattr(f, attr) == 0.0:
                    setattr(f, attr, safe_float(ov.get(av_key)))

            _fill("pe_ratio", "PERatio")
            _fill("peg_ratio", "PEGRatio")
            _fill("pb_ratio", "PriceToBookRatio")
            _fill("eps_ttm", "EPS")
            _fill("roe", "ReturnOnEquityTTM")
            _fill("roa", "ReturnOnAssetsTTM")
            _fill("operating_margin", "OperatingMarginTTM")
            _fill("profit_margin", "ProfitMargin")
            _fill("debt_to_equity", "DebtToEquityRatio")
            _fill("revenue_ttm", "RevenueTTM")
            _fill("gross_profit", "GrossProfitTTM")
            _fill("ev_ebitda", "EVToEBITDA")
            _fill("beta", "Beta")
            _fill("dividend_yield", "DividendYield")

            f.source = "yfinance+alpha_vantage"
            logger.debug("Alpha Vantage supplemented fundamentals for {}", ticker)

        except Exception as exc:
            logger.warning("Alpha Vantage supplement failed for {}: {}", ticker, exc)

        return f
