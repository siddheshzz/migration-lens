"""
Structured logging configuration.

Sets up a consistent log format across the entire application.
Sensitive values (API keys, passwords, PII) must never be logged.
"""

from __future__ import annotations

import logging
import sys


def get_logger(name: str) -> logging.Logger:
    """Return a configured logger for *name*.

    Log format includes timestamp, level, module name, and message.
    Does not add duplicate handlers if called multiple times.

    Parameters
    ----------
    name:
        Logger name — conventionally ``__name__`` of the calling module.

    Returns
    -------
    logging.Logger
        Configured logger instance.
    """
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(
        logging.Formatter(
            fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S",
        )
    )
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    return logger


def configure_logging(level: str = "INFO") -> None:
    """Set the root Migration Lens logger level.

    Parameters
    ----------
    level:
        Log level string: ``"DEBUG"``, ``"INFO"``, ``"WARNING"``, ``"ERROR"``.
    """
    logging.getLogger("migration_lens").setLevel(level.upper())
