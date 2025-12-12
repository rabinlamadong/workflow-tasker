from __future__ import annotations

import logging
import os
import sys
from typing import Optional

from app.config import get_settings


def setup_logging(level: Optional[str] = None) -> None:
    """Configure root logging to stdout with a concise format.

    If level is not provided, reads from settings.LOG_LEVEL or env LOG_LEVEL.
    Uses force=True to override any previous logging config (e.g., under uvicorn).
    """
    settings_level = (level or os.getenv("LOG_LEVEL") or get_settings().log_level).upper()
    logging.basicConfig(
        level=getattr(logging, settings_level, logging.INFO),
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
        handlers=[logging.StreamHandler(sys.stdout)],
        force=True,
    )
