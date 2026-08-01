"""
api/routes/history.py
GET /history           — All prediction history
GET /report/{ticker}   — Latest report for a specific ticker
"""

from fastapi import APIRouter, HTTPException, Query
from typing import Optional

from api.schemas import HistoryResponse
from database.db import db
from utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter()


@router.get(
    "/history",
    response_model=HistoryResponse,
    summary="Get prediction history",
    tags=["History"],
)
async def get_history(
    ticker: Optional[str] = Query(None, description="Filter by ticker"),
    limit: int = Query(50, description="Max records to return", ge=1, le=200),
):
    """Retrieve stored prediction history, optionally filtered by ticker."""
    logger.info("GET /history | ticker={} | limit={}", ticker, limit)
    try:
        predictions = db.get_predictions(ticker=ticker, limit=limit)
        stats = db.get_statistics()
        return HistoryResponse(
            predictions=predictions,
            statistics=stats,
            total=len(predictions),
        )
    except Exception as exc:
        logger.error("GET /history error: {}", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@router.get(
    "/report/{ticker}",
    summary="Get latest report for a ticker",
    tags=["History"],
)
async def get_report(ticker: str):
    """Get the most recent prediction and transcript for a specific ticker."""
    ticker = ticker.upper().strip()
    logger.info("GET /report/{}", ticker)
    try:
        preds = db.get_predictions(ticker=ticker, limit=1)
        if not preds:
            raise HTTPException(status_code=404, detail=f"No reports found for {ticker}")

        pred = preds[0]
        transcript = db.get_debate_transcript(pred["id"])
        return {
            "ticker": ticker,
            "prediction": pred,
            "transcript": transcript,
        }
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("GET /report/{} error: {}", ticker, exc)
        raise HTTPException(status_code=500, detail=str(exc))
