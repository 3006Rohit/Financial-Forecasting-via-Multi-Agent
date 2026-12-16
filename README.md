# Financial Forecasting via Multi-Agent Debate

A React dashboard and FastAPI backend for analyzing stocks. Bullish, bearish,
and neutral agents review the same market evidence in a LangGraph debate. A
weighted decision combines their final scores into a buy, hold, or sell signal.
The dashboard shows the decision, agent scores, debate transcript, and saved
forecast history.

## Hosted demo

[Open the dashboard](https://financial-forecasting-multi-agent.onrender.com/dashboard/) · [API docs](https://financial-forecasting-multi-agent.onrender.com/docs)

The demo runs on Render's free tier and may take a moment to wake up. It
shows an illustrative forecast while OpenRouter is unconfigured. Forecast
history uses local SQLite storage and can reset on a restart.

## Quick start

You'll need Python 3.12, Node.js 20.19+ or 22.12+, and an
[OpenRouter API key](https://openrouter.ai/settings/keys).

From the repository root, set up the backend.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

Add your `OPENROUTER_API_KEY` to `.env`. The example configuration selects
OpenRouter with `nvidia/nemotron-3.5-super-vl:free`. Keep the key in the
backend environment.

Build the React app and start FastAPI.

```sh
npm --prefix frontend ci
npm --prefix frontend run build
python -m uvicorn api.main:app --port 8000
```

Open http://localhost:8000/dashboard/ for the dashboard or
http://localhost:8000/docs for the interactive API reference. The dashboard
shows a labeled example until a live forecast completes. Choose one debate
round for your first run.

### Frontend development

With FastAPI running, start Vite with `npm --prefix frontend run dev` and
open http://localhost:5173/dashboard/. Vite proxies API requests to
`http://127.0.0.1:8000`. Set `FORECAST_API_URL` before starting Vite to use
another backend. Rebuild the frontend and restart FastAPI to serve the
production bundle.

### Docker

Create and configure `.env` as above, then run `docker compose up --build`.
The image builds React and serves it through FastAPI on port 8000. Compose
bind-mounts `data/` for SQLite history and `logs/` for application logs. For
optional local Ollama, point `OLLAMA_BASE_URL` at an Ollama server reachable
from the container.

## Data and models

| Input | Source |
| --- | --- |
| Prices, OHLCV, and fundamentals | Yahoo Finance via `yfinance`, with optional Alpha Vantage fallback |
| Company news | Yahoo Finance and Google News RSS, plus optional Finnhub and NewsAPI |
| Technical indicators | Calculated from historical OHLCV |
| News sentiment | VADER by default, with an optional FinBERT model |

OpenRouter mode accepts explicit `:free` model IDs and has no paid fallback.
Free model availability, rate limits, and latency vary. Start with one round
while verifying your setup. Override `OPENROUTER_MODEL` to try another
[free model](https://openrouter.ai/models?pricing=free) with JSON response
support. The default Nemotron model uses a strict response schema for the
debate agents and disables separate reasoning output.

Set `LLM_PROVIDER=gemini` with `GEMINI_API_KEY` to use Gemini, or
`LLM_PROVIDER=ollama` with `OLLAMA_BASE_URL` and `OLLAMA_MODEL` to use an
Ollama server. The example environment file lists optional data-source
credentials and debate settings.

For FinBERT, install `transformers` and `torch` separately in the Python
environment, then set `USE_FINBERT=true`. The first use downloads the model.

## API

| Method and path | Purpose |
| --- | --- |
| `POST /forecast` | Fetch market evidence, run the debate, and save the forecast |
| `POST /debate` | Run a debate with a supplied market context |
| `GET /history` | Read saved forecasts, optionally filtered by ticker |
| `GET /report/{ticker}` | Return the latest saved forecast and transcript as JSON |
| `GET /technical/{ticker}` | Calculate technical indicators and signals |
| `GET /fundamentals/{ticker}` | Read company fundamentals |
| `GET /sentiment/{ticker}` | Read news and sentiment analysis |
| `GET /health` | Check API, model configuration, and database status |

## Repository layout

| Path | Purpose |
| --- | --- |
| `frontend/` | React dashboard and Vite build |
| `api/` | FastAPI routes, schemas, and dashboard hosting |
| `agents/`, `debate/`, `graph/` | Agent prompts, orchestration, and decision scoring |
| `services/`, `technical/` | Market data, news, sentiment, model clients, and indicators |
| `database/` | SQLite forecast and transcript storage |
| `tests/` | Python tests for agents, sentiment, indicators, and health |

## Tests

```sh
python -m pip install pytest httpx
python -m pytest
npm --prefix frontend run build
```

Signals and confidence values are heuristic. The project is intended for
research and education. Forecast accuracy has not been established by a
backtest.

## License

MIT
