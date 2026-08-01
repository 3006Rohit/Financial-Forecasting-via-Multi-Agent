"""
utils/logger.py
==============================================================================
Structured logging setup using Loguru.

Features:
  - Console output with colour formatting
  - Rotating file logs (10 MB per file, 7-day retention)
  - Separate error log file
  - Consistent format across all modules
  - Context-aware log binding

Usage:
    from utils.logger import get_logger
    logger = get_logger(__name__)
    logger.info("Processing ticker: {}", ticker)
==============================================================================
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

from loguru import logger as _loguru_logger

from config.config import settings


# ── Log format strings ─────────────────────────────────────────────────────────
CONSOLE_FORMAT = (
    "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
    "<level>{level: <8}</level> | "
    "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
    "<level>{message}</level>"
)

FILE_FORMAT = (
    "{time:YYYY-MM-DD HH:mm:ss.SSS} | "
    "{level: <8} | "
    "{name}:{function}:{line} | "
    "{message}"
)


def setup_logging() -> None:
    """
    Configure Loguru with console + rotating file handlers.
    Called once at application startup.
    """
    # Remove default handler
    _loguru_logger.remove()

    # Console handler
    _loguru_logger.add(
        sys.stderr,
        format=CONSOLE_FORMAT,
        level=settings.log_level,
        colorize=True,
        backtrace=True,
        diagnose=settings.debug,
    )

    # Rotating info/debug log
    _loguru_logger.add(
        settings.logs_dir / "app_{time:YYYY-MM-DD}.log",
        format=FILE_FORMAT,
        level=settings.log_level,
        rotation="10 MB",
        retention="7 days",
        compression="zip",
        backtrace=True,
        diagnose=settings.debug,
    )

    # Error-only log for quick triage
    _loguru_logger.add(
        settings.logs_dir / "error_{time:YYYY-MM-DD}.log",
        format=FILE_FORMAT,
        level="ERROR",
        rotation="5 MB",
        retention="30 days",
        compression="zip",
        backtrace=True,
        diagnose=True,
    )


def get_logger(name: str, **context):
    """
    Returns a Loguru logger bound to the given module name and optional context.

    Args:
        name: Module name (typically __name__)
        **context: Extra key-value pairs to bind to every log record

    Returns:
        A bound Loguru logger instance
    """
    bound = _loguru_logger.bind(module=name, **context)
    return bound


# Run setup on import
setup_logging()
