"""
services/sentiment.py
==============================================================================
Sentiment analysis service for financial news.

Methods:
  1. VADER — rule-based, fast, no model download (default)
  2. FinBERT — transformer model optimised for finance (optional)
  3. Configured LLM — uses Gemini or Ollama for nuanced analysis

Each article gets a sentiment label (POSITIVE/NEGATIVE/NEUTRAL),
a score (-1 to +1), and a confidence (0 to 1).
==============================================================================
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional

from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
import requests

from config.config import settings
from services.gemini import generate_text
from services.openrouter import generate_text as generate_openrouter_text
from services.news import NewsArticle
from utils.helpers import safe_float, with_retry, utc_now_str
from utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class SentimentResult:
    """Aggregated sentiment result for a batch of articles."""

    overall_sentiment: str = "NEUTRAL"       # POSITIVE / NEGATIVE / NEUTRAL
    overall_score: float = 0.0               # -1 to +1 (weighted average)
    overall_confidence: float = 0.0          # 0 to 1
    positive_count: int = 0
    negative_count: int = 0
    neutral_count: int = 0
    total_articles: int = 0
    sentiment_distribution: dict = field(default_factory=dict)
    llm_summary: str = ""
    method_used: str = "vader"
    fetched_at: str = field(default_factory=utc_now_str)


class SentimentService:
    """
    Analyses sentiment for a list of NewsArticle objects.

    Pipeline:
      1. VADER scores every article (fast, no internet)
      2. FinBERT re-scores articles if USE_FINBERT=true
      3. The configured LLM generates a brief natural-language sentiment summary
    """

    def __init__(self) -> None:
        # VADER — always available
        self._vader = SentimentIntensityAnalyzer()

        # FinBERT — optional, loaded lazily
        self._finbert_pipeline = None
        self.use_finbert = settings.use_finbert

        logger.info(
            "SentimentService initialised | VADER: ✓ | FinBERT: {} | LLM: {}",
            "✓" if self.use_finbert else "✗ (disabled in config)",
            settings.active_llm_provider,
        )

    # ── Public API ────────────────────────────────────────────────────────────

    def analyse_articles(
        self,
        articles: List[NewsArticle],
        ticker: str = "",
    ) -> SentimentResult:
        """
        Run sentiment analysis on a list of news articles.

        Args:
            articles: List of NewsArticle objects.
            ticker:   Stock ticker for LLM context.

        Returns:
            SentimentResult with per-article annotations and aggregated stats.
        """
        if not articles:
            logger.warning("No articles provided for sentiment analysis.")
            return SentimentResult(total_articles=0)

        logger.info("Analysing sentiment for {} articles | ticker={}", len(articles), ticker)

        # Step 1: Score each article
        method = "vader"
        for article in articles:
            if self.use_finbert:
                self._score_finbert(article)
                method = "finbert"
            else:
                self._score_vader(article)

        # Step 2: Aggregate scores
        result = self._aggregate(articles, method)

        # Step 3: LLM summary
        result.llm_summary = self._llm_summary(articles, ticker)

        logger.info(
            "✓ Sentiment complete | {} | overall={} | score={:.3f}",
            ticker,
            result.overall_sentiment,
            result.overall_score,
        )
        return result

    def analyse_text(self, text: str) -> dict:
        """
        Analyse sentiment of a single text string using VADER.

        Returns:
            dict with keys: sentiment, score, confidence, compound
        """
        vs = self._vader.polarity_scores(text)
        compound = vs["compound"]
        sentiment = (
            "POSITIVE" if compound >= 0.05
            else "NEGATIVE" if compound <= -0.05
            else "NEUTRAL"
        )
        confidence = abs(compound)
        return {
            "sentiment": sentiment,
            "score": round(compound, 4),
            "confidence": round(confidence, 4),
            "compound": compound,
            "positive": vs["pos"],
            "negative": vs["neg"],
            "neutral": vs["neu"],
        }

    # ── VADER Scoring ─────────────────────────────────────────────────────────

    def _score_vader(self, article: NewsArticle) -> None:
        """Assign VADER sentiment scores to a single article (in-place)."""
        text = f"{article.title}. {article.summary}"
        vs = self._vader.polarity_scores(text)
        compound = vs["compound"]

        article.sentiment = (
            "POSITIVE" if compound >= 0.05
            else "NEGATIVE" if compound <= -0.05
            else "NEUTRAL"
        )
        article.sentiment_score = round(compound, 4)
        article.sentiment_confidence = round(abs(compound), 4)

    # ── FinBERT Scoring ───────────────────────────────────────────────────────

    def _load_finbert(self) -> bool:
        """Lazily load FinBERT pipeline. Returns True on success."""
        if self._finbert_pipeline is not None:
            return True
        try:
            from transformers import pipeline as hf_pipeline
            logger.info("Loading FinBERT model: {} …", settings.finbert_model)
            self._finbert_pipeline = hf_pipeline(
                "text-classification",
                model=settings.finbert_model,
                tokenizer=settings.finbert_model,
                truncation=True,
                max_length=512,
            )
            logger.info("✓ FinBERT loaded successfully.")
            return True
        except Exception as exc:
            logger.error("Failed to load FinBERT: {}. Falling back to VADER.", exc)
            self.use_finbert = False
            return False

    def _score_finbert(self, article: NewsArticle) -> None:
        """Score article with FinBERT (falls back to VADER on error)."""
        if not self._load_finbert():
            self._score_vader(article)
            return
        try:
            text = f"{article.title}. {article.summary}"[:512]
            result = self._finbert_pipeline(text)[0]
            label = result["label"].upper()
            score_raw = result["score"]

            label_map = {"POSITIVE": "POSITIVE", "NEGATIVE": "NEGATIVE", "NEUTRAL": "NEUTRAL"}
            sign_map = {"POSITIVE": 1, "NEGATIVE": -1, "NEUTRAL": 0}

            article.sentiment = label_map.get(label, "NEUTRAL")
            article.sentiment_score = round(sign_map.get(label, 0) * score_raw, 4)
            article.sentiment_confidence = round(score_raw, 4)
        except Exception as exc:
            logger.warning("FinBERT scoring failed: {}. Using VADER.", exc)
            self._score_vader(article)

    # ── Aggregation ───────────────────────────────────────────────────────────

    def _aggregate(self, articles: List[NewsArticle], method: str) -> SentimentResult:
        """Compute aggregate sentiment statistics from scored articles."""
        pos = sum(1 for a in articles if a.sentiment == "POSITIVE")
        neg = sum(1 for a in articles if a.sentiment == "NEGATIVE")
        neu = sum(1 for a in articles if a.sentiment == "NEUTRAL")
        total = len(articles)

        # Weighted average score (by confidence)
        weighted_sum = sum(a.sentiment_score * (a.sentiment_confidence or 0.5) for a in articles)
        weight_total = sum(a.sentiment_confidence or 0.5 for a in articles)
        avg_score = weighted_sum / weight_total if weight_total > 0 else 0.0

        overall = (
            "POSITIVE" if avg_score >= 0.05
            else "NEGATIVE" if avg_score <= -0.05
            else "NEUTRAL"
        )
        confidence = min(abs(avg_score) * 2, 1.0)

        return SentimentResult(
            overall_sentiment=overall,
            overall_score=round(avg_score, 4),
            overall_confidence=round(confidence, 4),
            positive_count=pos,
            negative_count=neg,
            neutral_count=neu,
            total_articles=total,
            sentiment_distribution={
                "positive_pct": round(pos / total * 100, 1),
                "negative_pct": round(neg / total * 100, 1),
                "neutral_pct": round(neu / total * 100, 1),
            },
            method_used=method,
        )

    # ── LLM Sentiment Summary ─────────────────────────────────────────────────

    @with_retry(max_attempts=2)
    def _llm_summary(self, articles: List[NewsArticle], ticker: str) -> str:
        """Generate a 2-3 sentence sentiment summary using the configured LLM."""
        headlines = "\n".join(
            f"- {a.title} [{a.sentiment}]" for a in articles[:8]
        )
        prompt = (
            f"You are a financial analyst. Based on these recent news headlines for {ticker}, "
            f"provide a concise 2-3 sentence summary of the current market sentiment. "
            f"Be specific about what is driving the sentiment.\n\n"
            f"Headlines:\n{headlines}\n\n"
            f"Sentiment Summary:"
        )
        try:
            if settings.active_llm_provider == "openrouter":
                return generate_openrouter_text(
                    prompt, model=settings.openrouter_model, temperature=0.3, max_tokens=512, timeout=30,
                ).strip()
            if settings.active_llm_provider == "gemini":
                return generate_text(
                    prompt, model=settings.gemini_model, temperature=0.3, max_tokens=2048, timeout=30,
                ).strip()
            resp = requests.post(
                f"{settings.ollama_base_url}/api/generate",
                json={
                    "model": settings.ollama_model,
                    "prompt": prompt,
                    "stream": False,
                    "options": {"num_predict": 200, "temperature": 0.3},
                },
                timeout=30,
            )
            resp.raise_for_status()
            return resp.json().get("response", "").strip()
        except Exception as exc:
            logger.warning("LLM sentiment summary failed: {}", exc)
            return ""
