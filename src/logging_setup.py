"""
Centralized logging setup for StoryBot.

Configures console logging and optional file logging based on configuration.
"""

from __future__ import annotations

import logging
import logging.handlers
import os

from .config import Config


def _ensure_parent_dir(path: str) -> None:
    directory = os.path.dirname(path)
    if directory and not os.path.exists(directory):
        os.makedirs(directory, exist_ok=True)


def setup_logging(config: Config) -> None:
    """Configure root logger according to provided config.

    - Level from config.log_level
    - Console handler always enabled
    - File handler enabled if config.log_file is set; defaults to data/bot.log
    """
    level_name: str = (config.log_level or "INFO").upper()
    level = getattr(logging, level_name, logging.INFO)

    logger = logging.getLogger()
    logger.setLevel(level)

    # Clear existing handlers to avoid duplicates on hot-reload
    logger.handlers.clear()

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # File handler (rotating)
    log_file: str = config.log_file or os.path.join("data", "bot.log")
    _ensure_parent_dir(log_file)
    file_handler = logging.handlers.RotatingFileHandler(
        filename=log_file,
        maxBytes=2 * 1024 * 1024,  # 2 MB per file
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setLevel(level)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    logging.getLogger(__name__).debug(
        "Logging initialized. level=%s, log_file=%s", level_name, log_file
    )
