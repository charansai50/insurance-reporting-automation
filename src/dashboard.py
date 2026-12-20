"""Refresh the self-contained HTML dashboard from the latest report data.

Injects the aggregated JSON into dashboard/index.template.html and writes
dashboard/index.html, so opening the file always shows the most recent run
(works offline, no server needed).
"""
from __future__ import annotations
import json
from pathlib import Path

from .config import DASHBOARD_DIR

TEMPLATE = DASHBOARD_DIR / "index.template.html"
OUTPUT = DASHBOARD_DIR / "index.html"


def refresh(payload: dict) -> Path:
    template = TEMPLATE.read_text()
    html = template.replace("__DATA__", json.dumps(payload))
    OUTPUT.write_text(html)
    return OUTPUT
