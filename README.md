# 🤖 Multi-Agent Debate System for Financial Forecasting

> **Three independent AI agents debate any stock from different perspectives before generating a final investment recommendation — powered entirely by local LLMs via Ollama.**

[![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)](https://python.org)
[![LangGraph](https://img.shields.io/badge/LangGraph-0.2+-green.svg)](https://langchain-ai.github.io/langgraph/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-red.svg)](https://fastapi.tiangolo.com)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.40+-orange.svg)](https://streamlit.io)
[![Ollama](https://img.shields.io/badge/Ollama-Local_LLM-purple.svg)](https://ollama.ai)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## 📋 Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [Features](#features)
- [Quick Start](#quick-start)
- [Project Structure](#project-structure)
- [Configuration](#configuration)
- [Usage](#usage)
- [API Reference](#api-reference)
- [Docker Deployment](#docker-deployment)
- [Supported Models](#supported-models)
- [Technical Indicators](#technical-indicators)

---

## Overview

The Multi-Agent Debate System collects real-time market data, calculates 19 technical indicators, fetches company fundamentals, aggregates news sentiment, and then runs a structured 3-round debate between:

| Agent | Persona | Objective |
|-------|---------|-----------|
| 🐂 **Bullish Agent** | Long-term growth investor (à la Peter Lynch) | Find every reason to BUY |
| 🐻 **Bearish Agent** | Professional short seller (à la Michael Burry) | Find every reason to SELL |
| ⚖️ **Neutral Agent** | Institutional equity analyst | Objective risk-adjusted assessment |

A **Decision Agent** then weighs all outputs (Bull 40%, Bear 40%, Neutral 20%) to produce a final investment signal: `STRONG BUY` / `BUY` / `HOLD` / `SELL` / `STRONG SELL`.

---

## Architecture

```
User Input (Ticker)
        │
        ▼
┌───────────────────────────────────┐
│         Data Collection Layer     │
│  yfinance │ Alpha Vantage │ RSS   │
│  19 Technical Indicators (ta)     │
│  VADER / FinBERT Sentiment        │
└─────────────────┬─────────────────┘
                  │ market_context
                  ▼
┌───────────────────────────────────┐
│     LangGraph StateGraph          │
│  Round 1: Initial Positions       │
│  Round 2: Rebuttals               │
│  Round 3: Final Conclusions       │
│  ┌──────┐ ┌──────┐ ┌─────────┐   │
│  │ Bull │ │ Bear │ │ Neutral │   │
│  └──────┘ └──────┘ └─────────┘   │
└─────────────────┬─────────────────┘
                  │ agent responses
                  ▼
┌───────────────────────────────────┐
│         Decision Agent            │
│  Weighted Score (40/40/20)        │
│  Signal + Probabilities + Risk    │
└─────────────────┬─────────────────┘
                  │
          ┌───────┴───────┐
          ▼               ▼
   FastAPI REST      SQLite DB
      (port 8000)
          │
          ▼
   Streamlit UI
    (port 8501)
```

---

## Features

- ✅ **100% Local** — No cloud LLM APIs required, runs entirely with Ollama
- ✅ **19 Technical Indicators** — RSI, MACD, EMA, SMA, ATR, ADX, VWAP, Bollinger Bands, CCI, OBV, MFI, Stochastic, and more
- ✅ **Real-time Data** — yfinance (free), Alpha Vantage (optional), Finnhub (optional)
- ✅ **Multi-source News** — Google News RSS + Yahoo Finance + Finnhub + NewsAPI
- ✅ **Multi-method Sentiment** — VADER (always on) + FinBERT (optional) + LLM summary
- ✅ **Structured 3-Round Debate** — LangGraph StateGraph with proper round tracking
- ✅ **Bloomberg-style Dashboard** — Dark theme, interactive Plotly charts, 9 tabs
- ✅ **REST API** — Full FastAPI backend with 7 endpoints
- ✅ **SQLite Database** — Stores all predictions and debate transcripts
- ✅ **Prediction Accuracy Tracking** — Compare predictions vs actual movements
- ✅ **Portfolio Watchlist** — Track multiple tickers
- ✅ **HTML Reports** — Exportable analysis reports
- ✅ **Docker Support** — One-command deployment

---

## Quick Start

### Prerequisites

1. **Python 3.11+**
2. **Ollama** installed and running: [https://ollama.ai](https://ollama.ai)
3. At least one model pulled: `ollama pull llama3.2`

### Installation

```bash
# 1. Clone the repository
git clone https://github.com/yourusername/multi-agent-debate-system.git
cd multi-agent-debate-system

# 2. Create virtual environment
python -m venv .venv
.venv\Scripts\activate  # Windows
# source .venv/bin/activate  # Linux/Mac

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment
copy .env.example .env
# Edit .env with your settings (optional API keys)

# 5. Start Ollama
ollama serve

# 6. Pull your preferred model
ollama pull llama3.2

# 7. Run the dashboard
streamlit run dashboard/app.py
```

Open your browser to **http://localhost:8501**

### Run the FastAPI Backend (Optional)

```bash
uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
```

API docs available at: **http://localhost:8000/docs**

---

## Project Structure

```
multi-agent-debate-system/
├── agents/                    # AI Agents
│   ├── base_agent.py          # Abstract base with Ollama communication
│   ├── bullish_agent.py       # 🐂 Growth investor persona
│   ├── bearish_agent.py       # 🐻 Short seller persona
│   ├── neutral_agent.py       # ⚖️ Institutional analyst persona
│   └── decision_agent.py      # Weighted final recommendation
│
├── graph/                     # LangGraph Pipeline
│   ├── state.py               # DebateState TypedDict
│   ├── nodes.py               # Node functions (round_1/2/3, decision)
│   └── debate_graph.py        # StateGraph builder
│
├── debate/                    # High-level Orchestration
│   └── engine.py              # DebateEngine — main entry point
│
├── services/                  # Data Services
│   ├── market_data.py         # yfinance + Alpha Vantage fallback
│   ├── fundamentals.py        # Company financials (30+ metrics)
│   ├── news.py                # Multi-source news aggregation
│   └── sentiment.py           # VADER + FinBERT + LLM sentiment
│
├── technical/                 # Technical Analysis
│   ├── indicators.py          # 19 indicators (ta library)
│   └── signals.py             # BULLISH/BEARISH/NEUTRAL signal generation
│
├── api/                       # FastAPI Backend
│   ├── main.py                # App factory + middleware
│   ├── schemas.py             # Pydantic request/response models
│   └── routes/                # Individual route modules
│       ├── forecast.py        # POST /forecast, POST /debate
│       ├── technical.py       # GET /technical/{ticker}
│       ├── fundamentals.py    # GET /fundamentals/{ticker}
│       ├── sentiment.py       # GET /sentiment/{ticker}
│       └── history.py         # GET /history, GET /report/{ticker}
│
├── dashboard/                 # Streamlit UI
│   ├── app.py                 # Main 9-tab dashboard
│   ├── styles.py              # Bloomberg dark theme CSS
│   └── components/
│       ├── charts.py          # Plotly chart builders
│       ├── metrics.py         # KPI and indicator cards
│       ├── debate_ui.py       # 3-column debate view
│       └── news_ui.py         # News cards with sentiment
│
├── database/                  # SQLite Storage
│   ├── models.py              # SQLAlchemy table definitions
│   └── db.py                  # CRUD operations
│
├── reports/                   # HTML Report Generation
│   └── report_generator.py
│
├── config/
│   └── config.py              # Pydantic settings (pydantic-settings)
│
├── utils/
│   ├── logger.py              # Loguru structured logging
│   ├── cache.py               # TTL-based in-memory caching
│   └── helpers.py             # Safe conversions, retry decorator, JSON extraction
│
├── tests/                     # pytest Test Suite
│   ├── test_technical.py
│   ├── test_agents.py
│   └── test_sentiment.py
│
├── data/                      # SQLite database (auto-created)
├── logs/                      # Application logs (auto-created)
├── reports_output/            # Generated HTML reports (auto-created)
│
├── requirements.txt
├── .env.example
├── Dockerfile
├── docker-compose.yml
└── README.md
```

---

## Configuration

Copy `.env.example` to `.env` and configure:

```env
# Required
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.2

# Optional — enables more data sources
ALPHA_VANTAGE_API_KEY=your_key_here
FINNHUB_API_KEY=your_key_here
NEWS_API_KEY=your_key_here

# Debate weights (must sum to ~1.0)
BULL_WEIGHT=0.40
BEAR_WEIGHT=0.40
NEUTRAL_WEIGHT=0.20

# Optional FinBERT (requires ~500MB download)
USE_FINBERT=false
```

---

## Usage

### Streamlit Dashboard (Recommended)

```bash
streamlit run dashboard/app.py
```

1. Enter a stock ticker (e.g., `AAPL`)
2. Select your Ollama model
3. Choose debate rounds (1–3)
4. Click **Run AI Debate Analysis**
5. Explore results across 9 tabs

### Python API

```python
from debate.engine import DebateEngine

engine = DebateEngine()
result = engine.run("AAPL", model="llama3.2", rounds=3)

print(result.final_decision.investment_signal)  # "BUY"
print(result.final_decision.overall_score)       # 67.5
print(result.final_decision.key_catalysts)       # ["Strong iPhone cycle", ...]
```

### Generate HTML Report

```python
from reports.report_generator import ReportGenerator

rg = ReportGenerator()
path = rg.save_report(result)
print(f"Report saved to: {path}")
```

---

## API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/forecast` | Full pipeline: data + debate + decision |
| `POST` | `/debate` | Debate only (provide market_context) |
| `GET` | `/technical/{ticker}` | All 19 technical indicators |
| `GET` | `/fundamentals/{ticker}` | Company fundamentals |
| `GET` | `/sentiment/{ticker}` | News + sentiment analysis |
| `GET` | `/history` | Stored prediction history |
| `GET` | `/report/{ticker}` | Latest stored report |
| `GET` | `/health` | API + Ollama status |

**Example:**
```bash
curl -X POST http://localhost:8000/forecast \
  -H "Content-Type: application/json" \
  -d '{"ticker": "AAPL", "model": "llama3.2", "rounds": 3}'
```

Interactive docs: **http://localhost:8000/docs**

---

## Docker Deployment

```bash
# Build and start all services (Ollama + API + Dashboard)
docker-compose up -d

# Check status
docker-compose ps

# View logs
docker-compose logs -f api

# Stop
docker-compose down
```

Services:
- **Ollama**: http://localhost:11434
- **FastAPI**: http://localhost:8000
- **Streamlit**: http://localhost:8501

---

## Supported Models

Configure in `.env` or select in the dashboard sidebar:

| Model | Size | Speed | Quality |
|-------|------|-------|---------|
| `llama3.2` | 2GB | ⚡⚡⚡ | ⭐⭐⭐⭐ |
| `mistral` | 4GB | ⚡⚡⚡ | ⭐⭐⭐⭐ |
| `qwen2.5` | 4GB | ⚡⚡ | ⭐⭐⭐⭐⭐ |
| `deepseek-r1` | 7GB | ⚡ | ⭐⭐⭐⭐⭐ |
| `gemma3` | 5GB | ⚡⚡ | ⭐⭐⭐⭐ |

Pull any model: `ollama pull <model-name>`

---

## Technical Indicators

| Category | Indicators |
|----------|-----------|
| **Momentum** | RSI, Stochastic Oscillator (K/D), Rate of Change |
| **Trend** | MACD, EMA (20/50/200), SMA (20/50/200), ADX (+DI/-DI), CCI, Golden/Death Cross |
| **Volatility** | ATR, Bollinger Bands (%B, Width), Historical Volatility (30d annualised) |
| **Volume** | OBV, MFI, VWAP |
| **Levels** | Support, Resistance |

---

## Running Tests

```bash
# All tests
pytest tests/ -v

# Specific test file
pytest tests/test_technical.py -v

# With coverage
pytest tests/ --cov=. --cov-report=html
```

---

## License

MIT License — see [LICENSE](LICENSE) for details.

---

## Disclaimer

⚠️ **This tool is for educational and research purposes only. It does not constitute financial advice. Always consult a qualified financial advisor before making investment decisions.**

## React dashboard

The React dashboard uses the FastAPI forecast, history, and health endpoints.
An illustrative example is labeled on screen until a live forecast completes.

1. Set up the Python dependencies and Ollama model using the Quick Start above.
2. Build the frontend with Node.js 20.19+ or 22.12+.

   ```sh
   cd frontend
   npm ci
   npm run build
   cd ..
   ```

3. Start FastAPI from the repository root.

   ```sh
   python -m uvicorn api.main:app --port 8000
   ```

Open http://localhost:8000/dashboard/ for the dashboard or
http://localhost:8000/docs for the API. For frontend development, run
`npm run dev` in `frontend` and open http://localhost:5173/dashboard/.
Vite proxies API calls to port 8000 by default. Set `FORECAST_API_URL` when
starting Vite to point it at another backend.

### Run the debate with OpenRouter free models

Create a key in [OpenRouter settings](https://openrouter.ai/settings/keys)
and configure the backend's local `.env`.

```dotenv
LLM_PROVIDER=openrouter
OPENROUTER_API_KEY=your_openrouter_api_key
OPENROUTER_MODEL=nvidia/nemotron-3.5-super-vl:free
```

Restart FastAPI and choose one debate round for the first forecast. OpenRouter
mode accepts only model IDs ending in `:free` and has no paid fallback. The key
stays on the backend. Free models have usage limits and can change. If a free
model becomes unavailable, choose another [free model](https://openrouter.ai/models?pricing=free)
with JSON response support. The default Nemotron model uses a strict response
schema for the debate agents and disables separate reasoning output.

### Run the debate with hosted Gemini

Create a key in [Google AI Studio](https://aistudio.google.com/apikey) and set
`LLM_PROVIDER=gemini` and `GEMINI_API_KEY` in the backend's local `.env`.
Restart FastAPI so it reads the new configuration. The default model is
`gemini-2.5-flash`. Set `GEMINI_MODEL` to another available Gemini model ID
as needed. Start with one debate round to reduce quota usage.

Forecasts send market evidence, headlines, and prior debate summaries to
Gemini. The credential stays on the backend. Gemini mode does not require an
Ollama server.
