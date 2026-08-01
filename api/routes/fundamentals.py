"""
api/routes/fundamentals.py
GET /fundamentals/{ticker}
"""

from fastapi import APIRouter, HTTPException
from api.schemas import FundamentalsResponse
from services.fundamentals import FundamentalsService
from utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter()


@router.get(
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
