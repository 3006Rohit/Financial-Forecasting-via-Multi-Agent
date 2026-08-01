"""
api/routes/technical.py
GET /technical/{ticker}
"""

from fastapi import APIRouter, HTTPException
import dataclasses

from api.schemas import TechnicalResponse
from services.market_data import MarketDataService
from technical.indicators import TechnicalIndicators
from technical.signals import SignalGenerator
from utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter()


@router.get(
    "/technical/{ticker}",
    response_model=TechnicalResponse,
    summary="Get technical indicators",
    tags=["Data"],
)
async def get_technical(ticker: str):
    """Fetch and compute all 19 technical indicators for a given ticker."""
    ticker = ticker.upper().strip()
    logger.info("GET /technical/{}", ticker)
    try:
        market_svc = MarketDataService()
        market_data = market_svc.get_market_data(ticker)
        if market_data.error:
            raise HTTPException(status_code=404, detail=f"No data for {ticker}: {market_data.error}")

        calc = TechnicalIndicators()
        indicators = calc.calculate(market_data.ohlcv, ticker)
        signals = SignalGenerator().generate(indicators)
        tech_score, tech_overall = SignalGenerator().aggregate_score(signals)

        return TechnicalResponse(
            ticker=ticker,
            indicators=indicators.to_llm_context(),
            signals=[dataclasses.asdict(s) for s in signals],
            technical_score=tech_score,
            technical_overall=tech_overall,
            error=indicators.error,
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("GET /technical/{} error: {}", ticker, exc)
        raise HTTPException(status_code=500, detail=str(exc))


"""
api/routes/fundamentals.py
GET /fundamentals/{ticker}
"""

from fastapi import APIRouter, HTTPException
from api.schemas import FundamentalsResponse
from services.fundamentals import FundamentalsService
from utils.logger import get_logger

logger = get_logger(__name__)
fundamentals_router = APIRouter()


@fundamentals_router.get(
    "/fundamentals/{ticker}",
    response_model=FundamentalsResponse,
    summary="Get company fundamentals",
    tags=["Data"],
)
async def get_fundamentals(ticker: str):
    """Fetch all fundamental financial metrics for a given ticker."""
    ticker = ticker.upper().strip()
    logger.info("GET /fundamentals/{}", ticker)
    try:
        svc = FundamentalsService()
        fund = svc.get_fundamentals(ticker)
        return FundamentalsResponse(
            ticker=ticker,
            fundamentals=fund.to_summary_dict(),
            error=fund.error,
        )
    except Exception as exc:
        logger.error("GET /fundamentals/{} error: {}", ticker, exc)
        raise HTTPException(status_code=500, detail=str(exc))
