"""
config/config.py
==============================================================================
Central configuration module for the Multi-Agent Debate System.

Uses pydantic-settings to load values from environment variables / .env file.
All other modules should import from this file rather than os.environ directly.
==============================================================================
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import List, Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


# ── Project Root ───────────────────────────────────────────────────────────────
ROOT_DIR: Path = Path(__file__).resolve().parent.parent
DATA_DIR: Path = ROOT_DIR / "data"
LOGS_DIR: Path = ROOT_DIR / "logs"
REPORTS_DIR: Path = ROOT_DIR / "reports_output"

# Ensure directories exist
for _dir in (DATA_DIR, LOGS_DIR, REPORTS_DIR):
    _dir.mkdir(parents=True, exist_ok=True)


class Settings(BaseSettings):
    """
    Application-wide settings loaded from environment variables or .env file.
    All values have sensible defaults so the app runs without any configuration.
    """

    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Application ────────────────────────────────────────────────────────────
    app_name: str = Field(default="Multi-Agent Debate System", description="Application name")
    app_version: str = Field(default="1.0.0", description="Application version")
    debug: bool = Field(default=False, description="Enable debug mode")
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = Field(
        default="INFO", description="Logging verbosity level"
    )

    # ── Ollama / LLM ──────────────────────────────────────────────────────────
    ollama_base_url: str = Field(
        default="http://localhost:11434", description="Ollama server URL"
    )
    ollama_model: str = Field(
        default="llama3.2:3b",
        description="Ollama model name. Supported: llama3.2:3b, mistral, qwen2.5, deepseek-r1, gemma3",
    )
    ollama_timeout: int = Field(default=120, description="LLM request timeout in seconds")
    ollama_num_predict: int = Field(default=2048, description="Max tokens to generate")

    llm_provider: Literal["auto", "openrouter", "gemini", "ollama"] = "auto"
    openrouter_api_key: SecretStr = SecretStr("")
    openrouter_model: str = "nvidia/nemotron-3.5-super-vl:free"
    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: str = "gemini-2.5-flash"

    @property
    def active_llm_provider(self) -> Literal["openrouter", "gemini", "ollama"]:
        if self.llm_provider != "auto":
            return self.llm_provider
        if self.openrouter_api_key.get_secret_value().strip():
            return "openrouter"
        return "gemini" if self.gemini_api_key.get_secret_value().strip() else "ollama"

    @property
    def default_llm_model(self) -> str:
        if self.active_llm_provider == "openrouter":
            return self.openrouter_model
        return self.gemini_model if self.active_llm_provider == "gemini" else self.ollama_model

    @property
    def missing_llm_key(self) -> str | None:
        provider = self.active_llm_provider
        if provider == "openrouter" and not self.openrouter_api_key.get_secret_value().strip():
            return "OPENROUTER_API_KEY"
        if provider == "gemini" and not self.gemini_api_key.get_secret_value().strip():
            return "GEMINI_API_KEY"
        return None

    # ── Optional External API Keys ────────────────────────────────────────────
    alpha_vantage_api_key: str = Field(default="", description="Alpha Vantage API key")
    finnhub_api_key: str = Field(default="", description="Finnhub API key")
    news_api_key: str = Field(default="", description="NewsAPI key")

    # ── FastAPI Server ────────────────────────────────────────────────────────
    api_host: str = Field(default="0.0.0.0", description="API server host")
    api_port: int = Field(default=8000, description="API server port")
    api_reload: bool = Field(default=False, description="Hot reload for development")

    # ── Streamlit Dashboard ───────────────────────────────────────────────────
    dashboard_port: int = Field(default=8501, description="Streamlit port")

    # ── Database ──────────────────────────────────────────────────────────────
    database_url: str = Field(
        default=f"sqlite:///{DATA_DIR}/debate_system.db",
        description="SQLAlchemy database connection URL",
    )

    # ── Cache ─────────────────────────────────────────────────────────────────
    cache_ttl_seconds: int = Field(default=300, description="API response cache TTL")
    cache_max_size: int = Field(default=128, description="Max cached items")

    # ── Debate Engine ─────────────────────────────────────────────────────────
    debate_rounds: int = Field(default=3, description="Number of debate rounds (1-5)")
    bull_weight: float = Field(default=0.40, description="Bullish agent weight in final score")
    bear_weight: float = Field(default=0.40, description="Bearish agent weight in final score")
    neutral_weight: float = Field(default=0.20, description="Neutral agent weight in final score")

    # ── FinBERT ───────────────────────────────────────────────────────────────
    use_finbert: bool = Field(default=False, description="Enable FinBERT sentiment model")
    finbert_model: str = Field(default="ProsusAI/finbert", description="HuggingFace FinBERT model ID")

    # ── Data Settings ─────────────────────────────────────────────────────────
    price_history_days: int = Field(default=365, description="Days of historical price data")
    news_max_articles: int = Field(default=10, description="Max news articles to fetch")

    # ── Supported Models ──────────────────────────────────────────────────────
    supported_models: List[str] = Field(
        default=["llama3.2:3b", "llama3.2", "mistral", "qwen2.5", "deepseek-r1", "gemma3"],
        description="List of supported Ollama models",
    )

    @field_validator("debate_rounds")
    @classmethod
    def validate_rounds(cls, v: int) -> int:
        if not 1 <= v <= 5:
            raise ValueError("debate_rounds must be between 1 and 5")
        return v

    @field_validator("bull_weight", "bear_weight", "neutral_weight")
    @classmethod
    def validate_weights(cls, v: float) -> float:
        if not 0.0 <= v <= 1.0:
            raise ValueError("Weights must be between 0.0 and 1.0")
        return v

    @property
    def has_alpha_vantage(self) -> bool:
        """Returns True if Alpha Vantage API key is configured."""
        return bool(self.alpha_vantage_api_key)

    @property
    def has_finnhub(self) -> bool:
        """Returns True if Finnhub API key is configured."""
        return bool(self.finnhub_api_key)

    @property
    def has_newsapi(self) -> bool:
        """Returns True if NewsAPI key is configured."""
        return bool(self.news_api_key)

    @property
    def data_dir(self) -> Path:
        return DATA_DIR

    @property
    def logs_dir(self) -> Path:
        return LOGS_DIR

    @property
    def reports_dir(self) -> Path:
        return REPORTS_DIR


# ── Singleton Settings Instance ────────────────────────────────────────────────
settings = Settings()
