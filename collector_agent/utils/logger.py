"""
Logger utility — structured, colored console + file logging.
No external dependencies beyond the stdlib and `rich`.
"""

import logging
import sys
from pathlib import Path
from datetime import datetime

from rich.console import Console
from rich.logging import RichHandler


def get_logger(name: str, log_dir: Path | None = None, brand_slug: str = "") -> logging.Logger:
    """
    Return a configured logger.

    Args:
        name:       Module / component name (used as logger name).
        log_dir:    If provided, a log file is also written here.
        brand_slug: Included in the log filename when log_dir is given.
    """
    logger = logging.getLogger(name)

    # Avoid adding handlers multiple times if called again
    if logger.handlers:
        return logger

    logger.setLevel(logging.DEBUG)

    # ── Console handler (Rich colored output) ────────────────────────────────
    console_handler = RichHandler(
        console=Console(stderr=True),
        show_time=True,
        show_level=True,
        show_path=False,
        markup=True,
        rich_tracebacks=True,
    )
    console_handler.setLevel(logging.INFO)
    logger.addHandler(console_handler)

    # ── File handler (plain text, DEBUG level) ───────────────────────────────
    if log_dir is not None:
        log_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.utcnow().strftime("%Y%m%dT%H%M%S")
        slug = f"{brand_slug}_" if brand_slug else ""
        log_file = log_dir / f"{slug}{timestamp}.log"

        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(
            logging.Formatter(
                fmt="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
                datefmt="%Y-%m-%dT%H:%M:%SZ",
            )
        )
        logger.addHandler(file_handler)
        logger.info(f"Log file: [dim]{log_file}[/dim]")

    return logger
