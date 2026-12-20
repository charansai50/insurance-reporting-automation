"""Orchestrator: run the end-to-end reporting pipeline.

    python -m src.pipeline --period daily
    python -m src.pipeline --period monthly --date 2026-11-15

Steps: ensure warehouse -> run report SQL -> write styled Excel + CSVs ->
refresh the HTML dashboard -> record the run. Exit code 0 on success, 1 on
failure (so a scheduler/cron can alert).
"""
from __future__ import annotations
import argparse
import csv
import sys
import time
import traceback
from datetime import datetime

from . import __version__
from . import database as db
from . import dashboard
from .config import DB_PATH, OUTPUT_DIR, LOSS_RATIO_TARGET_PCT
from .excel_writer import ReportWorkbook
from .run_log import get_logger, record_run, recent_runs
from .seed import seed

log = get_logger()


# --- formatting helpers -----------------------------------------------------
def gbp(v):   return f"£{v:,.0f}" if v is not None else "—"
def kshort(v): return f"£{v/1e6:.1f}M" if v and v >= 1e6 else f"£{(v or 0)/1e3:.0f}k"
def pct(v):   return f"{v:.1f}%" if v is not None else "—"
def num(v):   return f"{v:,.0f}" if v is not None else "—"


def ensure_warehouse(reseed: bool, rows: int) -> dict:
    if reseed or not DB_PATH.exists():
        log.info("Seeding warehouse (%s policies target)…", f"{rows:,}")
        info = seed(n_policies=rows)
        log.info("Seeded %s policies, %s claims.", f"{info['policies']:,}", f"{info['claims']:,}")
        return info
    return {}


def resolve_target(conn, period: str, date_arg: str | None):
    """Return the report_date (daily) or month (monthly) to run for."""
    if period == "daily":
        if date_arg:
            return date_arg
        row = conn.execute("SELECT MAX(sale_date) m FROM policies").fetchone()
        return row["m"]
    # monthly — default to the latest *complete* month (not the current partial one)
    if date_arg:
        return date_arg[:7]
    row = conn.execute(
        "SELECT MAX(strftime('%Y-%m', sale_date)) m FROM policies "
        "WHERE strftime('%Y-%m', sale_date) < strftime('%Y-%m', 'now')").fetchone()
    if row and row["m"]:
        return row["m"]
    row = conn.execute("SELECT MAX(strftime('%Y-%m', sale_date)) m FROM policies").fetchone()
    return row["m"]


def write_csvs(sections: dict, out_dir):
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, (cols, rows) in sections.items():
        with (out_dir / f"{name}.csv").open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=cols)
            w.writeheader()
            w.writerows(rows)


def build(period: str, target: str, conn) -> tuple[dict, list, dict]:
    """Return (sections dict, excel section specs, dashboard payload data)."""
    kpi = db.run_scalar_dict("kpi_overview", conn=conn)

    sections: dict[str, tuple] = {}
    specs: list[dict] = []

    def add(key, sql, params=None, title=None, chart=None, sheet=None):
        cols, rows = db.run(sql, params, conn=conn)
        sections[key] = (cols, rows)
        specs.append({"sheet": sheet or title or key, "title": title or key,
                      "columns": cols, "rows": rows, "chart": chart})
        return cols, rows

    if period == "daily":
        from datetime import date, timedelta
        d = date.fromisoformat(target)
        start = (d - timedelta(days=29)).isoformat()
        add("daily_snapshot", "daily_snapshot", {"report_date": target},
            title=f"Daily — {target}", sheet="Today")
        add("last_30_days", "sales_by_day", {"start_date": start, "end_date": target},
            title="Last 30 days", sheet="Last 30 Days")
    else:
        add("monthly_snapshot", "monthly_snapshot", {"month": target},
            title=f"Month — {target}", sheet="This Month")

    add("sales_by_month", "sales_by_month", title="Monthly sales", sheet="Monthly Trend",
        chart={"type": "bar", "cat": "month_year", "values": ["gross_premium"],
               "title": "Gross written premium by month"})
    add("loss_ratio_by_month", "loss_ratio_by_month", title="Loss ratio by month",
        sheet="Loss Ratio",
        chart={"type": "line", "cat": "month_year", "values": ["loss_ratio_pct"],
               "title": "Monthly loss ratio %"})
    add("claims_by_type", "claims_by_type", title="Claims by type", sheet="Claims by Type")
    if period == "monthly":
        add("by_product", "by_product", title="Product profitability", sheet="By Product")
        add("by_destination", "by_destination", title="Destination performance", sheet="By Destination")
    add("data_quality", "data_quality", title="Data-quality checks", sheet="Data Quality")

    payload = {
        "kpi": kpi,
        "sales_monthly": sections["sales_by_month"][1],
        "loss_ratio_monthly": sections["loss_ratio_by_month"][1],
        "claims_by_type": sections["claims_by_type"][1],
        "data_quality": sections["data_quality"][1],
    }
    return sections, specs, (kpi, payload)


def kpi_cards(kpi: dict) -> list[tuple[str, str, str]]:
    lr = kpi.get("loss_ratio_pct")
    status = "good" if lr is not None and lr < LOSS_RATIO_TARGET_PCT else (
        "warn" if lr is not None and lr < 100 else "bad")
    return [
        ("Gross written premium", kshort(kpi.get("gross_written_premium")), ""),
        ("Policies sold", num(kpi.get("policies")), ""),
        ("Claims paid", kshort(kpi.get("claims_paid")), ""),
        ("Loss ratio", pct(kpi.get("loss_ratio_pct")), status),
        ("Claim frequency", pct(kpi.get("claim_frequency_pct")), ""),
        ("Active policies", num(kpi.get("active_policies")), ""),
    ]


def run_pipeline(period: str, date_arg: str | None, reseed: bool, rows: int) -> int:
    t0 = time.perf_counter()
    seed_info = ensure_warehouse(reseed, rows)
    conn = db.get_connection()
    try:
        target = resolve_target(conn, period, date_arg)
        log.info("Building %s report for %s", period, target)
        sections, specs, (kpi, dash_data) = build(period, target, conn)

        counts = conn.execute(
            "SELECT (SELECT COUNT(*) FROM policies) p, (SELECT COUNT(*) FROM claims) c").fetchone()
        n_pol, n_clm = counts["p"], counts["c"]

        # --- Excel ----------------------------------------------------------
        label = target.replace("-", "")
        xlsx_path = OUTPUT_DIR / f"{period}_report_{label}.xlsx"
        wb = ReportWorkbook(
            title=f"Travel Insurance — {period.title()} Report",
            subtitle=f"Report period: {target}   ·   generated {datetime.now():%Y-%m-%d %H:%M}")
        wb.add_summary(kpi_cards(kpi))
        for s in specs:
            wb.add_table(s["sheet"], s["title"], s["columns"], s["rows"], s["chart"])
        wb.save(xlsx_path)
        log.info("Excel written: %s", xlsx_path.name)

        # --- CSVs -----------------------------------------------------------
        csv_dir = OUTPUT_DIR / "csv" / f"{period}_{label}"
        write_csvs(sections, csv_dir)
        log.info("CSVs written: %s/", csv_dir)

        # --- data-quality gate ---------------------------------------------
        dq_fail = sum(1 for r in sections["data_quality"][1] if r["result"] != "PASS")
        if dq_fail:
            log.warning("%s data-quality check(s) FAILED — see Data Quality sheet.", dq_fail)

        duration = round(time.perf_counter() - t0, 2)

        # --- run record (needed before dashboard so it shows this run) ------
        record = {
            "run_number": len(recent_runs(10_000)) + 1,
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "period": period, "report_date": target,
            "rows_policies": n_pol, "rows_claims": n_clm,
            "duration_sec": duration, "dq_failures": dq_fail,
            "excel": xlsx_path.name, "status": "SUCCESS",
        }
        record_run(record)

        # --- dashboard refresh ---------------------------------------------
        meta = {"generated_at": record["generated_at"], "period": period,
                "report_date": target, "run_number": record["run_number"],
                "duration_sec": duration, "rows_policies": n_pol, "rows_claims": n_clm,
                "pipeline": f"reporting-automation v{__version__}"}
        dash_data["meta"] = meta
        dash_data["recent_runs"] = recent_runs(8)
        dashboard.refresh(dash_data)
        log.info("Dashboard refreshed: dashboard/index.html")

        log.info("DONE in %ss — %s policies, %s claims, %s DQ failures.",
                 duration, f"{n_pol:,}", f"{n_clm:,}", dq_fail)
        print(f"\n  Excel:     output/{xlsx_path.name}")
        print(f"  CSVs:      output/csv/{period}_{label}/")
        print(f"  Dashboard: dashboard/index.html  (run #{record['run_number']})\n")
        return 0
    finally:
        conn.close()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Automated travel-insurance reporting pipeline")
    ap.add_argument("--period", choices=["daily", "monthly"], default="daily",
                    help="report granularity (default: daily)")
    ap.add_argument("--date", help="report date YYYY-MM-DD (daily) or any date in the month "
                                    "(monthly). Default: latest date with data.")
    ap.add_argument("--reseed", action="store_true", help="rebuild the sample warehouse first")
    ap.add_argument("--rows", type=int, default=30000, help="policies to generate when seeding")
    args = ap.parse_args(argv)
    try:
        return run_pipeline(args.period, args.date, args.reseed, args.rows)
    except Exception as exc:  # noqa: BLE001 — top-level guard for the scheduler
        log.error("PIPELINE FAILED: %s", exc)
        log.debug(traceback.format_exc())
        record_run({"run_number": len(recent_runs(10_000)) + 1,
                    "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "period": args.period, "report_date": args.date or "",
                    "duration_sec": 0, "status": "FAILED", "error": str(exc)})
        return 1


if __name__ == "__main__":
    sys.exit(main())
