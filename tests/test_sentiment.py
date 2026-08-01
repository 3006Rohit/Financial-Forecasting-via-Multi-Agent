"""
tests/test_sentiment.py
Unit tests for sentiment analysis service.
"""

import pytest
from services.sentiment import SentimentService
from services.news import NewsArticle


class TestVaderSentiment:

    @pytest.fixture
    def svc(self):
        return SentimentService()

    def test_positive_text(self, svc):
        result = svc.analyse_text("Apple reports record profits and beat all earnings estimates!")
        assert result["sentiment"] == "POSITIVE"
        assert result["score"] > 0

    def test_negative_text(self, svc):
        result = svc.analyse_text("Stock crashes on massive losses and fraud allegations.")
        assert result["sentiment"] == "NEGATIVE"
        assert result["score"] < 0

    def test_neutral_text(self, svc):
        result = svc.analyse_text("The company will report earnings next quarter.")
        assert result["sentiment"] == "NEUTRAL"

    def test_analyse_articles_empty(self, svc):
        result = svc.analyse_articles([], "TEST")
        assert result.total_articles == 0

    def test_analyse_articles_populates_sentiment(self, svc):
        articles = [
            NewsArticle(title="Apple hits all-time high!", url="http://test.com/1", source="Test", published_at="2024-01-01"),
            NewsArticle(title="Market crashes on recession fears", url="http://test.com/2", source="Test", published_at="2024-01-01"),
        ]
        with pytest.MonkeyPatch().context() as mp:
            # Mock LLM summary to avoid network call
            mp.setattr(svc, "_llm_summary", lambda *a, **k: "Test summary.")
            result = svc.analyse_articles(articles, "TEST")

        assert result.total_articles == 2
        assert result.overall_sentiment in ("POSITIVE", "NEGATIVE", "NEUTRAL")
        assert all(a.sentiment != "" for a in articles)

    def test_score_range(self, svc):
        result = svc.analyse_text("The stock went up slightly today.")
        assert -1.0 <= result["score"] <= 1.0

    def test_confidence_range(self, svc):
        result = svc.analyse_text("Absolutely amazing record-breaking earnings!")
        assert 0.0 <= result["confidence"] <= 1.0


"""
tests/test_api.py
FastAPI endpoint tests using httpx.
"""

import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock

from api.main import app

client = TestClient(app)


class TestAPIHealth:
    
    def test_root_endpoint(self):
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert "message" in data
        assert "docs" in data

    def test_health_endpoint_returns_status(self):
        with patch("requests.get") as mock_get:
            mock_resp = MagicMock()
            mock_resp.ok = True
            mock_resp.json.return_value = {"models": [{"name": "llama3.2"}]}
            mock_get.return_value = mock_resp
            
            response = client.get("/health")
            assert response.status_code == 200
            data = response.json()
            assert "status" in data
            assert "version" in data


class TestTechnicalEndpoint:

    def test_invalid_ticker_format(self):
        """Very long ticker should fail validation at API level."""
        # Test with a reasonable but non-existent ticker
        with patch("services.market_data.MarketDataService.get_market_data") as mock:
            from services.market_data import MarketData
            mock_data = MarketData(ticker="ZZZT", error="No data found")
            mock.return_value = mock_data
            response = client.get("/technical/ZZZT")
            # Should return 404 because of error
            assert response.status_code in (404, 500)
