"""
api/routes/sentiment.py
GET /sentiment/{ticker}
"""

from fastapi import APIRouter, HTTPException
import dataclasses

from api.schemas import SentimentResponse
from services.market_data import MarketDataService
from services.news import NewsService
from services.sentiment import SentimentService
from utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter()


@router.get(
    "/sentiment/{ticker}",
    response_model=SentimentResponse,
    summary="Get sentiment analysis",
    tags=["Data"],
)
async def get_sentiment(ticker: str):
    """Fetch news and run sentiment analysis for a given ticker."""
    ticker = ticker.upper().strip()
    logger.info("GET /sentiment/{}", ticker)
    try:
        market_svc = MarketDataService()
        md = market_svc.get_market_data(ticker)

        news_svc = NewsService()
        articles = news_svc.get_news(ticker=ticker, company_name=md.company_name)

        sent_svc = SentimentService()
        sentiment = sent_svc.analyse_articles(articles, ticker)

        return SentimentResponse(
            ticker=ticker,
            sentiment=dataclasses.asdict(sentiment),
            news_articles=[dataclasses.asdict(a) for a in articles],
        )
    except Exception as exc:
        logger.error("GET /sentiment/{} error: {}", ticker, exc)
        raise HTTPException(status_code=500, detail=str(exc))
