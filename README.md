# Automated Insurance Reporting Pipeline

A scheduled **Python + SQL** pipeline that replaces a manual reporting chore: it
queries the data warehouse, builds a **formatted Excel workbook + CSV extracts**,
and **refreshes a live dashboard** — on a daily and monthly schedule, with logging,
run history and data-quality gating.

> Built to demonstrate *"identify opportunities to automate existing manual
> reporting"* and *"reliability, efficiency and scalability of reporting."*

![Dashboard](docs/dashboard-top.png)
![Pipeline run history](docs/dashboard-runs.png)

---

## The problem it solves

> *Before:* every morning an analyst opens the database, runs a handful of SQL
> queries, copies the results into an Excel template, reformats them, and emails
> the file. ~30 minutes/day, error-prone, not auditable.
>
> *After:* `./scripts/run_daily.sh` (scheduled via cron) does the whole thing in
> **~0.3 seconds** — same SQL, a styled multi-sheet workbook, CSVs, a refreshed
> dashboard, and a logged, verifiable run record. Zero manual steps.

## What it demonstrates

| Job requirement | How this project hits it |
|-----------------|--------------------------|
| **Automate manual reporting** | One command / one cron entry turns SQL queries into Excel + CSV + a refreshed dashboard |
| **Reliability** | Structured logging, a `run_history.jsonl` audit trail, a data-quality gate, and non-zero exit codes so a scheduler can alert on failure |
| **Efficiency** | Full daily report builds in ~0.3s; parameterised queries; banded, formatted output an analyst can use directly |
| **Scalability** | Driver-agnostic data layer — swap the bundled SQLite sample for the PostgreSQL warehouse by changing one setting; queries are plain SQL files |
| SQL + Python | 10 parameterised `.sql` reports run from a small, typed Python pipeline |
| Insurance domain | policies, premiums, claims, **loss ratio**, risk tiers, settlement |

---

## Quickstart

**Prerequisites:** Python 3.10+ (no database needed — a sample SQLite warehouse is
seeded automatically on first run).

```bash
python3 -m venv .venv
```

```bash
./.venv/bin/python -m pip install -r requirements.txt
```

```bash
./.venv/bin/python run.py --period daily
```

That seeds the sample warehouse (first run only) and produces:

```
output/daily_report_YYYYMMDD.xlsx        ← styled, multi-sheet Excel
output/csv/daily_YYYYMMDD/*.csv          ← one CSV per report table
dashboard/index.html                     ← refreshed dashboard (open it in a browser)
logs/run_history.jsonl                   ← audit trail of every run
```

Other runs:

```bash
./.venv/bin/python run.py --period monthly              # last complete month
./.venv/bin/python run.py --period daily --date 2026-07-15
./.venv/bin/python run.py --period monthly --reseed     # rebuild sample data first
```

Open **`dashboard/index.html`** in your browser to see the refreshed dashboard.

---

## Automating it (cron)

Install the schedule — daily at 07:00, monthly on the 1st at 07:30:

```bash
./scripts/install_cron.sh
```

Remove it again with `./scripts/install_cron.sh --remove`. The wrapper scripts
(`scripts/run_daily.sh`, `scripts/run_monthly.sh`) resolve their own paths and
append to `logs/cron_*.log`, so they run cleanly under cron's minimal environment.

> macOS/Linux use cron here; the same `run.py` command drops straight into
> Windows Task Scheduler or Power Automate for a Windows shop.

---

## What's in the Excel report

A single workbook (openpyxl — no manual formatting) with:

- **Summary** — KPI cards (GWP, policies, claims paid, loss ratio with RAG colour)
- **Today / This Month** — the period snapshot
- **Monthly Trend** — sales by month + a native **bar chart**
- **Loss Ratio** — monthly loss ratio + a native **line chart**, with
  conditional formatting (green < 70%, amber 70–100%, red ≥ 100%)
- **Claims by Type**, **By Product**, **By Destination** (monthly)
- **Data Quality** — the checks that ran on this build

---

## How it works

```
                 ┌──────────────┐   SQL files (sql/*.sql)
   cron / CLI ──▶│  pipeline.py │──────────────────────────┐
                 └──────┬───────┘                           ▼
                        │                          ┌──────────────────┐
         ensure ──────▶ │ ◀── database.py ────────▶│  warehouse (DB)  │
         warehouse      │     (SQLite / Postgres)   │  policies+claims │
                        │                           └──────────────────┘
          ┌─────────────┼─────────────┬───────────────────┐
          ▼             ▼             ▼                   ▼
    excel_writer   CSV export   dashboard.py         run_log.py
   output/*.xlsx  output/csv/*  dashboard/index.html logs/run_history.jsonl
```

**Reliability detail:** every run is timed, logged to a dated log file, and
appended to `run_history.jsonl` with row counts, duration, DQ failures and a
SUCCESS/FAILED status. The data-quality checks run on every build; failures are
surfaced in the log, the Excel, and the dashboard. A failed run exits non-zero so
cron (or any scheduler) can trigger an alert.

## Scalability — using a real warehouse

The bundled SQLite database stands in for production so the repo runs anywhere.
The data-access layer (`src/database.py`) reads plain `.sql` files, so pointing at
the PostgreSQL star schema from the companion **`travel-insurance-bi`** project is
a configuration change, not a rewrite: install `psycopg2-binary`, set the
connection in `.env`, and the same reports run against millions of rows.

---

## Project structure

```
reporting-automation/
├── run.py                     entry point  (python run.py --period daily)
├── requirements.txt           openpyxl (stdlib does the rest)
├── src/
│   ├── pipeline.py            orchestrator: ensure DB → query → Excel/CSV → dashboard → log
│   ├── database.py            driver-agnostic query runner (loads sql/*.sql)
│   ├── seed.py                synthetic warehouse generator (SQLite)
│   ├── excel_writer.py        styled multi-sheet .xlsx with charts (openpyxl)
│   ├── dashboard.py           refreshes the self-contained HTML dashboard
│   ├── run_log.py             logging + run-history audit trail
│   └── config.py              paths & settings (.env override)
├── sql/                       10 parameterised report queries
├── scripts/
│   ├── run_daily.sh / run_monthly.sh   cron wrappers
│   └── install_cron.sh                 install/remove the schedule
├── dashboard/
│   ├── index.template.html    template the pipeline injects data into
│   └── index.html             generated — the live dashboard
├── output/ · logs/            generated reports & logs (git-ignored)
└── docs/                      screenshots
```

## Notes

- **Synthetic data only** — generated locally (fixed seed for reproducibility);
  no real policyholders.
- Generated reports (`output/`), logs and the `.db` file are git-ignored; they are
  rebuilt by running the pipeline.
