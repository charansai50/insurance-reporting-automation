"""Build a formatted, multi-sheet Excel report with openpyxl.

Produces a workbook with:
  * a Summary sheet of KPI cards
  * one sheet per report table (styled header, number formats, auto width,
    conditional formatting on loss-ratio columns)
  * native Excel charts (monthly GWP bar, loss-ratio line)
No templates or screenshots — a real .xlsx an analyst can open and pivot.
"""
from __future__ import annotations
from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

# --- palette (hex without the # for openpyxl) -------------------------------
NAVY   = "1F3A5F"
BLUE   = "257DE0"
LIGHT  = "EAF2FB"
GREY   = "F4F6F8"
WHITE  = "FFFFFF"
INK    = "191919"
GOOD   = "107C41"
WARN   = "BF8F00"
BAD    = "C0392B"

THIN = Side(style="thin", color="D9D9D9")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def _fmt_for(col: str) -> str | None:
    c = col.lower()
    if any(k in c for k in ("premium", "paid", "incurred", "commission", "amount")):
        return '£#,##0'
    if any(k in c for k in ("pct", "ratio", "frequency")):
        return '0.0"%"'
    if "days" in c:
        return '0.0'
    if any(k in c for k in ("policies", "claims", "count", "declined", "rows", "sold")):
        return '#,##0'
    return None


class ReportWorkbook:
    def __init__(self, title: str, subtitle: str):
        self.wb = Workbook()
        self._summary = self.wb.active
        self._summary.title = "Summary"
        self._title = title
        self._subtitle = subtitle

    # -- summary sheet (KPI cards) -------------------------------------------
    def add_summary(self, kpis: list[tuple[str, str, str]]):
        ws = self._summary
        ws.sheet_view.showGridLines = False
        ws["B2"] = self._title
        ws["B2"].font = Font(size=18, bold=True, color=INK)
        ws["B3"] = self._subtitle
        ws["B3"].font = Font(size=11, color="666666")

        # kpis: list of (label, value_str, status in {'', 'good','warn','bad'})
        col = 2
        row = 5
        per_row = 3
        for i, (label, value, status) in enumerate(kpis):
            c = col + (i % per_row) * 3
            r = row + (i // per_row) * 4
            lab = ws.cell(row=r, column=c, value=label)
            lab.font = Font(size=10, color="666666")
            val = ws.cell(row=r + 1, column=c, value=value)
            color = {"good": GOOD, "warn": WARN, "bad": BAD}.get(status, NAVY)
            val.font = Font(size=20, bold=True, color=color)
            # card background across two columns
            for rr in (r, r + 1):
                for cc in (c, c + 1):
                    cell = ws.cell(row=rr, column=cc)
                    cell.fill = PatternFill("solid", fgColor=GREY)
            ws.merge_cells(start_row=r, start_column=c, end_row=r, end_column=c + 1)
            ws.merge_cells(start_row=r + 1, start_column=c, end_row=r + 1, end_column=c + 1)
        for cc in range(2, 11):
            ws.column_dimensions[get_column_letter(cc)].width = 13

    # -- a data table sheet ---------------------------------------------------
    def add_table(self, sheet: str, title: str, columns: list[str],
                  rows: list[dict], chart: dict | None = None):
        ws = self.wb.create_sheet(sheet)
        ws.sheet_view.showGridLines = False
        ws["A1"] = title
        ws["A1"].font = Font(size=14, bold=True, color=INK)

        header_row = 3
        # header
        for j, col in enumerate(columns, start=1):
            cell = ws.cell(row=header_row, column=j, value=col.replace("_", " ").title())
            cell.font = Font(bold=True, color=WHITE)
            cell.fill = PatternFill("solid", fgColor=NAVY)
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            cell.border = BORDER
        # body
        for i, rowdict in enumerate(rows):
            r = header_row + 1 + i
            banded = PatternFill("solid", fgColor=LIGHT) if i % 2 else PatternFill("solid", fgColor=WHITE)
            for j, col in enumerate(columns, start=1):
                cell = ws.cell(row=r, column=j, value=rowdict.get(col))
                cell.fill = banded
                cell.border = BORDER
                fmt = _fmt_for(col)
                if fmt:
                    cell.number_format = fmt
                if j == 1:
                    cell.font = Font(bold=False, color=INK)
                else:
                    cell.alignment = Alignment(horizontal="right")
        last_row = header_row + len(rows)

        # conditional formatting on any loss-ratio column (RAG by target bands)
        for j, col in enumerate(columns, start=1):
            if "loss_ratio" in col.lower():
                letter = get_column_letter(j)
                rng = f"{letter}{header_row+1}:{letter}{last_row}"
                ws.conditional_formatting.add(rng, CellIsRule(
                    operator="greaterThanOrEqual", formula=["100"],
                    fill=PatternFill("solid", fgColor="F4C7C3"), font=Font(color=BAD, bold=True)))
                ws.conditional_formatting.add(rng, CellIsRule(
                    operator="between", formula=["70", "99.9999"],
                    fill=PatternFill("solid", fgColor="FCE4A6")))
                ws.conditional_formatting.add(rng, CellIsRule(
                    operator="lessThan", formula=["70"],
                    fill=PatternFill("solid", fgColor="C6EFCE"), font=Font(color=GOOD)))

        # auto column widths
        for j, col in enumerate(columns, start=1):
            width = max(len(col) + 2, 12)
            for rowdict in rows:
                v = rowdict.get(col)
                width = max(width, len(f"{v}") + 2 if v is not None else width)
            ws.column_dimensions[get_column_letter(j)].width = min(width, 34)
        ws.freeze_panes = ws.cell(row=header_row + 1, column=1)

        if chart:
            self._add_chart(ws, chart, columns, header_row, last_row)

    def _add_chart(self, ws, chart, columns, header_row, last_row):
        kind = chart["type"]
        cat_col = columns.index(chart["cat"]) + 1
        val_cols = [columns.index(v) + 1 for v in chart["values"]]
        obj = (LineChart() if kind == "line" else BarChart())
        obj.title = chart.get("title", "")
        obj.height, obj.width = 8.5, 20
        obj.style = 2
        cats = Reference(ws, min_col=cat_col, min_row=header_row + 1, max_row=last_row)
        for vc in val_cols:
            data = Reference(ws, min_col=vc, min_row=header_row, max_row=last_row)
            obj.add_data(data, titles_from_data=True)
        obj.set_categories(cats)
        if kind == "line":
            for s in obj.series:
                s.smooth = False
        anchor_col = get_column_letter(len(columns) + 2)
        ws.add_chart(obj, f"{anchor_col}{header_row}")

    def save(self, path: Path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.wb.save(str(path))
        return path
