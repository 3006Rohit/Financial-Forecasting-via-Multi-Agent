"""
utils/helpers.py
==============================================================================
Common helper functions and utilities used across the project.

Includes:
  - safe type conversions (safe_float, safe_int)
  - number formatting (format_number, format_currency, format_percentage)
  - retry decorator with exponential back-off
  - JSON validation and parsing helpers
  - signal colour helpers
  - date/time utilities
==============================================================================
"""

from __future__ import annotations

import json
import re
import time
from datetime import datetime, timezone
from functools import wraps
from typing import Any, Callable, Dict, List, Optional, TypeVar, Union

from tenacity import (
    RetryError,
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
    before_sleep_log,
)

from utils.logger import get_logger

logger = get_logger(__name__)

F = TypeVar("F", bound=Callable[..., Any])


# ══════════════════════════════════════════════════════════════════════════════
# Type-safe Conversions
# ══════════════════════════════════════════════════════════════════════════════

def safe_float(value: Any, default: float = 0.0) -> float:
    """
    Convert any value to float, returning `default` on failure.

    Args:
        value: Input value of any type.
        default: Fallback if conversion fails.

    Returns:
        Float value or default.
    """
    try:
        if value is None or (isinstance(value, float) and value != value):  # NaN check
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def safe_int(value: Any, default: int = 0) -> int:
    """Convert any value to int, returning `default` on failure."""
    try:
        if value is None:
            return default
        return int(float(value))
    except (TypeError, ValueError):
        return default


def safe_str(value: Any, default: str = "N/A") -> str:
    """Convert any value to str, returning `default` for None/empty."""
    if value is None:
        return default
    result = str(value).strip()
    return result if result else default


# ══════════════════════════════════════════════════════════════════════════════
# Number Formatting
# ══════════════════════════════════════════════════════════════════════════════

def format_number(value: float, decimals: int = 2) -> str:
    """
    Format a number with thousand separators.

    Examples:
        format_number(1234567.89) → "1,234,567.89"
    """
    try:
        return f"{value:,.{decimals}f}"
    except (TypeError, ValueError):
        return "N/A"


def format_currency(value: float, symbol: str = "$", decimals: int = 2) -> str:
    """
    Format a value as currency.

    Examples:
        format_currency(1234.5) → "$1,234.50"
    """
    try:
        return f"{symbol}{value:,.{decimals}f}"
    except (TypeError, ValueError):
        return "N/A"


def format_large_number(value: float) -> str:
    """
    Format large numbers with B/M/K suffixes.

    Examples:
        format_large_number(2_500_000_000) → "$2.50B"
        format_large_number(500_000)       → "$500.00K"
    """
    try:
        v = float(value)
        if abs(v) >= 1e12:
            return f"${v / 1e12:.2f}T"
        elif abs(v) >= 1e9:
            return f"${v / 1e9:.2f}B"
        elif abs(v) >= 1e6:
            return f"${v / 1e6:.2f}M"
        elif abs(v) >= 1e3:
            return f"${v / 1e3:.2f}K"
        else:
            return f"${v:.2f}"
    except (TypeError, ValueError):
        return "N/A"


def format_percentage(value: float, decimals: int = 2) -> str:
    """
    Format a ratio (0.05) as percentage string ("5.00%").

    Args:
        value: Ratio value (0–1 range assumed). If > 1, treated as already in percent.
    """
    try:
        pct = value * 100 if abs(value) <= 1.0 else value
        sign = "+" if pct > 0 else ""
        return f"{sign}{pct:.{decimals}f}%"
    except (TypeError, ValueError):
        return "N/A"


# ══════════════════════════════════════════════════════════════════════════════
# Retry Decorator
# ══════════════════════════════════════════════════════════════════════════════

def with_retry(
    max_attempts: int = 3,
    min_wait: float = 1.0,
    max_wait: float = 10.0,
    exceptions: tuple = (Exception,),
) -> Callable[[F], F]:
    """
    Decorator that retries a function with exponential back-off.

    Args:
        max_attempts: Maximum number of attempts.
        min_wait: Minimum wait between retries (seconds).
        max_wait: Maximum wait between retries (seconds).
        exceptions: Exception types to catch and retry on.

    Usage:
        @with_retry(max_attempts=3)
        def fetch_data(): ...
    """
    def decorator(func: F) -> F:
        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            last_exc: Optional[Exception] = None
            for attempt in range(1, max_attempts + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as exc:
                    last_exc = exc
                    if attempt < max_attempts:
                        wait = min(min_wait * (2 ** (attempt - 1)), max_wait)
                        logger.warning(
                            "Attempt {}/{} failed for {}. Retrying in {:.1f}s. Error: {}",
                            attempt,
                            max_attempts,
                            func.__qualname__,
                            wait,
                            str(exc),
                        )
                        time.sleep(wait)
                    else:
                        logger.error(
                            "All {} attempts failed for {}. Last error: {}",
                            max_attempts,
                            func.__qualname__,
                            str(exc),
                        )
            raise last_exc  # type: ignore[misc]

        return wrapper  # type: ignore[return-value]

    return decorator


# ══════════════════════════════════════════════════════════════════════════════
# JSON Utilities
# ══════════════════════════════════════════════════════════════════════════════

def extract_json_from_text(text: str) -> Optional[Dict[str, Any]]:
    """
    Extract the first valid JSON object from arbitrary text.

    This is used to parse LLM responses that may contain text before/after JSON.

    Args:
        text: Raw text that may contain a JSON block.

    Returns:
        Parsed dictionary or None if no valid JSON found.
    """
    # Try direct parse first
    try:
        return json.loads(text.strip())
    except json.JSONDecodeError:
        pass

    # Look for ```json ... ``` block
    code_block = re.search(r"```(?:json)?\s*([\s\S]*?)```", text, re.IGNORECASE)
    if code_block:
        try:
            return json.loads(code_block.group(1).strip())
        except json.JSONDecodeError:
            pass

    # Look for { ... } block (last resort)
    brace_match = re.search(r"\{[\s\S]*\}", text)
    if brace_match:
        try:
            return json.loads(brace_match.group())
        except json.JSONDecodeError:
            pass

    logger.warning("Could not extract JSON from LLM response: {}...", text[:200])
    return None


def validate_agent_response(
    data: Optional[Dict[str, Any]],
    required_keys: List[str],
) -> bool:
    """
    Check that a parsed agent response contains all required keys.

    Args:
        data: Parsed JSON dictionary.
        required_keys: List of mandatory keys.

    Returns:
        True if all keys are present, False otherwise.
    """
    if data is None:
        return False
    missing = [k for k in required_keys if k not in data]
    if missing:
        logger.warning("Agent response missing required keys: {}", missing)
        return False
    return True


# ══════════════════════════════════════════════════════════════════════════════
# Signal / Colour Helpers
# ══════════════════════════════════════════════════════════════════════════════

SIGNAL_COLORS = {
    "STRONG BUY": "#00C851",
    "BUY": "#4CAF50",
    "HOLD": "#FFC107",
    "SELL": "#FF4444",
    "STRONG SELL": "#CC0000",
    "BULLISH": "#4CAF50",
    "BEARISH": "#FF4444",
    "NEUTRAL": "#FFC107",
}


def signal_to_color(signal: str) -> str:
    """Map an investment signal string to its hex colour code."""
    return SIGNAL_COLORS.get(signal.upper(), "#9E9E9E")


def score_to_signal(score: float) -> str:
    """
    Convert a normalised score (0–100) to an investment signal.

    Thresholds:
        ≥ 75  → STRONG BUY
        ≥ 60  → BUY
        ≥ 40  → HOLD
        ≥ 25  → SELL
        < 25  → STRONG SELL
    """
    if score >= 75:
        return "STRONG BUY"
    elif score >= 60:
        return "BUY"
    elif score >= 40:
        return "HOLD"
    elif score >= 25:
        return "SELL"
    else:
        return "STRONG SELL"


def risk_to_label(risk_score: float) -> str:
    """Convert a risk score (0–100) to a risk label."""
    if risk_score >= 75:
        return "VERY HIGH"
    elif risk_score >= 55:
        return "HIGH"
    elif risk_score >= 35:
        return "MEDIUM"
    elif risk_score >= 15:
        return "LOW"
    else:
        return "VERY LOW"


# ══════════════════════════════════════════════════════════════════════════════
# Date / Time Utilities
# ══════════════════════════════════════════════════════════════════════════════

def utc_now() -> datetime:
    """Return current UTC time as a timezone-aware datetime."""
    return datetime.now(tz=timezone.utc)


def utc_now_str(fmt: str = "%Y-%m-%d %H:%M:%S UTC") -> str:
    """Return current UTC time as a formatted string."""
    return utc_now().strftime(fmt)


def timestamp_to_str(ts: Union[int, float, datetime], fmt: str = "%Y-%m-%d %H:%M") -> str:
    """Convert a Unix timestamp or datetime to a formatted string."""
    try:
        if isinstance(ts, (int, float)):
            dt = datetime.fromtimestamp(ts, tz=timezone.utc)
        else:
            dt = ts
        return dt.strftime(fmt)
    except Exception:
        return "N/A"
