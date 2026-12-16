"""
api/schemas.py
==============================================================================
Pydantic request/response schemas for the FastAPI REST API.
All schemas use Pydantic v2 syntax.
==============================================================================
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, field_validator


# ── Request Schemas ────────────────────────────────────────────────────────────

class ForecastRequest(BaseModel):
    """Request body for POST /forecast"""
    ticker: str = Field(..., description="Stock ticker symbol", min_length=1, max_length=10, examples=["AAPL"])
    model: Optional[str] = Field(None, description="Model ID for the configured provider. Defaults to config value.")
    rounds: Optional[int] = Field(None, description="Debate rounds (1-3). Defaults to config value.", ge=1, le=3)

    @field_validator("ticker")
    @classmethod
    def uppercase_ticker(cls, v: str) -> str:
        return v.upper().strip()


class DebateRequest(BaseModel):
    """Request body for POST /debate (debate-only, assumes data already collected)"""
    ticker: str = Field(..., description="Stock ticker symbol")
    market_context: Dict[str, Any] = Field(..., description="Pre-collected market context dict")
    model: Optional[str] = Field(None, description="Model ID for the configured provider")
    rounds: Optional[int] = Field(None, description="Debate rounds", ge=1, le=3)

    @field_validator("ticker")
    @classmethod
    def uppercase_ticker(cls, v: str) -> str:
        return v.upper().strip()


class PortfolioAddRequest(BaseModel):
    """Request body for adding to portfolio"""
    ticker: str
    company_name: Optional[str] = ""


# ── Response Schemas ───────────────────────────────────────────────────────────

class FinalDecisionSchema(BaseModel):
    """Final investment decision from the Decision Agent"""
    ticker: str
    overall_score: float
    bull_score: float
    bear_score: float
    neutral_score: float
    risk_score: float
    buy_probability: float
    sell_probability: float
    hold_probability: float
    overall_confidence: float
    risk_level: str
    risk_label: str
    investment_signal: str
    trend_direction: str
    signal_color: str
    short_explanation: str
    long_explanation: str
    key_catalysts: List[str]
    key_risks: List[str]
    key_uncertainties: List[str]
    debate_rounds_completed: int
    total_latency_ms: float
    generated_at: str


class ForecastResponse(BaseModel):
    """Full response from POST /forecast"""
    success: bool
    ticker: str
    prediction_id: Optional[int] = None
    final_decision: Optional[FinalDecisionSchema] = None
    market_data: Dict[str, Any] = {}
    fundamentals: Dict[str, Any] = {}
    indicators: Dict[str, Any] = {}
    technical_score: float = 50.0
    technical_overall: str = "NEUTRAL"
    sentiment: Dict[str, Any] = {}
    news_articles: List[Dict[str, Any]] = []
    full_transcript: List[Dict[str, Any]] = []
    debate_history: List[str] = []
    total_duration_seconds: float = 0.0
    error: Optional[str] = None


class TechnicalResponse(BaseModel):
    """Response from GET /technical/{ticker}"""
    ticker: str
    indicators: Dict[str, Any]
    signals: List[Dict[str, Any]]
    technical_score: float
    technical_overall: str
    error: Optional[str] = None


class FundamentalsResponse(BaseModel):
    """Response from GET /fundamentals/{ticker}"""
    ticker: str
    fundamentals: Dict[str, Any]
    error: Optional[str] = None


class SentimentResponse(BaseModel):
    """Response from GET /sentiment/{ticker}"""
    ticker: str
    sentiment: Dict[str, Any]
    news_articles: List[Dict[str, Any]]
    error: Optional[str] = None


class HistoryItem(BaseModel):
    """Single item in prediction history"""
    id: int
    ticker: str
    company_name: str
    current_price: float
    investment_signal: str
    overall_score: float
    risk_label: str
    overall_confidence: float
    model_used: str
    created_at: Any
    prediction_correct: Optional[bool] = None


class HistoryResponse(BaseModel):
    """Response from GET /history"""
    predictions: List[Dict[str, Any]]
    statistics: Dict[str, Any]
    total: int


class APIStatusResponse(BaseModel):
    """API health check response"""
    status: str
    version: str
    ollama_status: str
    llm_provider: str
    llm_status: str
    model: str
    database_status: str
    cache_stats: Dict[str, Any]
