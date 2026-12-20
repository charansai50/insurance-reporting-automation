"""Central configuration for the reporting pipeline.

All paths are derived from the project root so the tool runs from anywhere.
Any value can be overridden with an environment variable (optionally placed in
a `.env` file at the project root — see config/.env.example).
"""
from __future__ import annotations
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load_dotenv(path: Path) -> None:
    """Minimal .env loader (no third-party dependency)."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv(ROOT / ".env")


def _p(env: str, default: Path) -> Path:
    return Path(os.environ.get(env, str(default)))


# --- paths ------------------------------------------------------------------
DB_PATH       = _p("REPORTING_DB", ROOT / "data" / "warehouse.db")
OUTPUT_DIR    = _p("REPORTING_OUTPUT", ROOT / "output")
LOG_DIR       = _p("REPORTING_LOGS", ROOT / "logs")
SQL_DIR       = ROOT / "sql"
DASHBOARD_DIR = ROOT / "dashboard"
DATA_DIR      = ROOT / "data"

# --- reporting parameters ---------------------------------------------------
# Loss-ratio underwriting target, used for RAG status in the reports.
LOSS_RATIO_TARGET_PCT = float(os.environ.get("LOSS_RATIO_TARGET_PCT", "70"))
CURRENCY = os.environ.get("REPORTING_CURRENCY", "GBP")

for _d in (OUTPUT_DIR, LOG_DIR, DATA_DIR):
    _d.mkdir(parents=True, exist_ok=True)
