"""
services/news.py
==============================================================================
Financial news aggregation service.

Sources (all free):
  1. Google News RSS  — No key required
  2. Yahoo Finance News  — via yfinance (no key required)
  3. Finnhub News  — requires FINNHUB_API_KEY
  4. NewsAPI  — requires NEWS_API_KEY (100 req/day free tier)

Returns a de-duplicated, sorted list of NewsArticle objects.
==============================================================================
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from typing import List, Optional
from urllib.parse import quote_plus

import feedparser
import requests
import yfinance as yf

from config.config import settings
from utils.cache import cached
from utils.helpers import safe_str, with_retry, timestamp_to_str, utc_now_str
from utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class NewsArticle:
    """Represents a single financial news article."""

    title: str
    url: str
    source: str
    published_at: str
    summary: str = ""
    sentiment: str = "NEUTRAL"          # Set by SentimentService
    sentiment_score: float = 0.0        # -1 to +1
    sentiment_confidence: float = 0.0   # 0 to 1
    article_id: str = ""

    def __post_init__(self) -> None:
        # Create stable ID from URL hash
        if not self.article_id:
            self.article_id = hashlib.md5(self.url.encode()).hexdigest()[:12]


class NewsService:
    """
    Aggregates news from multiple free sources and returns a sorted,
    de-duplicated list of NewsArticle objects.
    """

    GOOGLE_NEWS_RSS = "https://news.google.com/rss/search?q={query}&hl=en-US&gl=US&ceid=US:en"
    FINNHUB_BASE = "https://finnhub.io/api/v1/company-news"
    NEWSAPI_BASE = "https://newsapi.org/v2/everything"

    def __init__(self) -> None:
        self.has_finnhub = settings.has_finnhub
        self.has_newsapi = settings.has_newsapi
        logger.info(
            "NewsService initialised | Finnhub: {} | NewsAPI: {}",
            "✓" if self.has_finnhub else "✗",
            "✓" if self.has_newsapi else "✗",
        )

    @cached(ttl=300)
    def get_news(
        self,
        ticker: str,
        company_name: str = "",
        max_articles: int = None,
    ) -> List[NewsArticle]:
        """
        Fetch, de-duplicate, and return news articles for a stock.

        Args:
            ticker:       Stock symbol (e.g., "AAPL")
            company_name: Optional company name for improved search
            max_articles: Maximum articles to return (default from config)

        Returns:
            List of NewsArticle objects sorted newest-first.
        """
        max_articles = max_articles or settings.news_max_articles
        ticker = ticker.upper().strip()
        search_term = company_name if company_name else ticker

        logger.info("Fetching news for {} | max={}", ticker, max_articles)

        articles: List[NewsArticle] = []
        seen_ids: set = set()

        def _add(new_articles: List[NewsArticle]) -> None:
            for art in new_articles:
                if art.article_id not in seen_ids:
                    seen_ids.add(art.article_id)
                    articles.append(art)

        # Source 1: Yahoo Finance (most reliable, no key)
        _add(self._fetch_yahoo_finance(ticker))

        # Source 2: Google News RSS
        _add(self._fetch_google_news(search_term))

        # Source 3: Finnhub (if key available)
        if self.has_finnhub:
            _add(self._fetch_finnhub(ticker))

        # Source 4: NewsAPI (if key available)
        if self.has_newsapi:
            _add(self._fetch_newsapi(search_term))

        # Sort by published date (newest first) and trim
        articles.sort(key=lambda a: a.published_at, reverse=True)
        result = articles[:max_articles]

        logger.info(
            "✓ Collected {} unique news articles for {} from {} sources",
            len(result),
            ticker,
            sum([1, bool(self.has_finnhub), bool(self.has_newsapi)]) + 1,
        )
        return result

    # ── Yahoo Finance News ────────────────────────────────────────────────────

    @with_retry(max_attempts=2)
    def _fetch_yahoo_finance(self, ticker: str) -> List[NewsArticle]:
        """Fetch news from Yahoo Finance via yfinance library."""
        articles = []
        try:
            yf_ticker = yf.Ticker(ticker)
            raw_news = yf_ticker.news or []

            for item in raw_news:
                title = safe_str(item.get("title"))
                url = safe_str(item.get("link") or item.get("url"), "")
                publisher = safe_str(item.get("publisher"))
                pub_ts = item.get("providerPublishTime", 0)
                pub_str = timestamp_to_str(pub_ts) if pub_ts else utc_now_str()
                summary = safe_str(item.get("summary") or item.get("description"), "")

                if title and url:
                    articles.append(
                        NewsArticle(
                            title=title,
                            url=url,
                            source=f"Yahoo Finance / {publisher}",
                            published_at=pub_str,
                            summary=summary[:500],
                        )
                    )

            logger.debug("Yahoo Finance returned {} articles for {}", len(articles), ticker)
        except Exception as exc:
            logger.warning("Yahoo Finance news failed for {}: {}", ticker, exc)
        return articles

    # ── Google News RSS ───────────────────────────────────────────────────────

    @with_retry(max_attempts=2)
    def _fetch_google_news(self, query: str) -> List[NewsArticle]:
        """Fetch news from Google News RSS feed."""
        articles = []
        try:
            url = self.GOOGLE_NEWS_RSS.format(query=quote_plus(f"{query} stock"))
            feed = feedparser.parse(url)

            for entry in feed.entries[:15]:
                title = safe_str(getattr(entry, "title", ""))
                link = safe_str(getattr(entry, "link", ""))
                source = safe_str(getattr(entry, "source", {}).get("title", "Google News"))
                pub = getattr(entry, "published", utc_now_str())
                summary = safe_str(getattr(entry, "summary", ""))

                # Strip HTML tags from summary
                import re
                summary = re.sub(r"<[^>]+>", "", summary)[:500]

                if title and link:
                    articles.append(
                        NewsArticle(
                            title=title,
                            url=link,
                            source=f"Google News / {source}",
                            published_at=pub,
                            summary=summary,
                        )
                    )

            logger.debug("Google News returned {} articles for query '{}'", len(articles), query)
        except Exception as exc:
            logger.warning("Google News RSS failed for '{}': {}", query, exc)
        return articles

    # ── Finnhub ───────────────────────────────────────────────────────────────

    @with_retry(max_attempts=2)
    def _fetch_finnhub(self, ticker: str) -> List[NewsArticle]:
        """Fetch company news from Finnhub API."""
        articles = []
        try:
            today = datetime.now(tz=timezone.utc)
            from_date = (today - timedelta(days=7)).strftime("%Y-%m-%d")
            to_date = today.strftime("%Y-%m-%d")

            resp = requests.get(
                self.FINNHUB_BASE,
                params={
                    "symbol": ticker,
                    "from": from_date,
                    "to": to_date,
                    "token": settings.finnhub_api_key,
                },
                timeout=10,
            )
            resp.raise_for_status()
            news_list = resp.json()

            for item in news_list[:15]:
                title = safe_str(item.get("headline"))
                url = safe_str(item.get("url"), "")
                source = safe_str(item.get("source", "Finnhub"))
                pub_ts = item.get("datetime", 0)
                pub_str = timestamp_to_str(pub_ts) if pub_ts else utc_now_str()
                summary = safe_str(item.get("summary"), "")[:500]

                if title and url:
                    articles.append(
                        NewsArticle(
                            title=title,
                            url=url,
                            source=f"Finnhub / {source}",
                            published_at=pub_str,
                            summary=summary,
                        )
                    )

            logger.debug("Finnhub returned {} articles for {}", len(articles), ticker)
        except Exception as exc:
            logger.warning("Finnhub news failed for {}: {}", ticker, exc)
        return articles

    # ── NewsAPI ───────────────────────────────────────────────────────────────

    @with_retry(max_attempts=2)
    def _fetch_newsapi(self, query: str) -> List[NewsArticle]:
        """Fetch news from NewsAPI (100 requests/day free tier)."""
        articles = []
        try:
            from_date = (datetime.now(tz=timezone.utc) - timedelta(days=7)).strftime("%Y-%m-%d")
            resp = requests.get(
                self.NEWSAPI_BASE,
                params={
                    "q": f"{query} stock",
                    "from": from_date,
                    "sortBy": "publishedAt",
                    "language": "en",
                    "pageSize": 10,
                    "apiKey": settings.news_api_key,
                },
                timeout=10,
            )
            resp.raise_for_status()
            data = resp.json()

            for item in data.get("articles", []):
                title = safe_str(item.get("title"))
                url = safe_str(item.get("url"), "")
                source = safe_str(item.get("source", {}).get("name", "NewsAPI"))
                pub = safe_str(item.get("publishedAt", utc_now_str()))
                description = safe_str(item.get("description") or item.get("content"), "")[:500]

                if title and url and title != "[Removed]":
                    articles.append(
                        NewsArticle(
                            title=title,
                            url=url,
                            source=f"NewsAPI / {source}",
                            published_at=pub,
                            summary=description,
                        )
                    )

            logger.debug("NewsAPI returned {} articles for '{}'", len(articles), query)
        except Exception as exc:
            logger.warning("NewsAPI failed for '{}': {}", query, exc)
        return articles
