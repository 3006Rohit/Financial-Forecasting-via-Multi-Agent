# ==============================================================================
# Dockerfile — Multi-Agent Debate System
# Multi-stage build for production deployment
# ==============================================================================

FROM python:3.11-slim AS base

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONFAULTHANDLER=1 \
    PIP_NO_CACHE_DIR=off \
    PIP_DISABLE_PIP_VERSION_CHECK=on \
    PIP_DEFAULT_TIMEOUT=100

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    git \
    && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# ── Dependencies ───────────────────────────────────────────────────────────────
FROM base AS deps

COPY requirements.txt .
RUN pip install --upgrade pip && \
    pip install -r requirements.txt

# ── Final Image ────────────────────────────────────────────────────────────────
FROM deps AS final

# Copy project files
COPY . .

# Create necessary directories
RUN mkdir -p data logs reports_output

# Create .env from example if not present
RUN if [ ! -f .env ]; then cp .env.example .env; fi

# Expose ports
EXPOSE 8000 8501

# Default command: start FastAPI
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
