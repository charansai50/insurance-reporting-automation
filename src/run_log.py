"""Run history + logging — the reliability/observability layer.

Every pipeline execution appends a structured record to logs/run_history.jsonl
and a human-readable log file, so failed or slow runs are visible.
"""
from __future__ import annotations
import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from .config import LOG_DIR

HISTORY = LOG_DIR / "run_history.jsonl"


def get_logger(name: str = "pipeline") -> logging.Logger:
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger
    logger.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s  %(levelname)-7s  %(message)s", "%Y-%m-%d %H:%M:%S")
    stream = logging.StreamHandler()
    stream.setFormatter(fmt)
    logger.addHandler(stream)
    fileh = logging.FileHandler(LOG_DIR / f"pipeline_{datetime.now():%Y%m%d}.log")
    fileh.setFormatter(fmt)
    logger.addHandler(fileh)
    return logger


def record_run(record: dict) -> None:
    record = {"logged_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), **record}
    with HISTORY.open("a") as fh:
        fh.write(json.dumps(record) + "\n")


def recent_runs(n: int = 10) -> list[dict]:
    if not HISTORY.exists():
        return []
    lines = HISTORY.read_text().splitlines()[-n:]
    return [json.loads(line) for line in lines]
