"""
reports.py - Commander-style reports from the tracker database.

  1. Status summary  - how many items and how many dollars sit in each status
  2. Aging report    - items stuck too long in one stage
  3. Excel export    - both reports plus the reconciliation findings, one sheet each

Run python -m tracker.load first.
Usage:  python -m tracker.reports
        python -m tracker.reports --excel data/turnin_report.xlsx
"""
import argparse
import sqlite3
from datetime import date

from tracker import reconcile

DB = "data/tracker.db"
ORDER = ["IDENTIFIED", "INSPECTED", "SCHEDULED", "TURNED_IN", "CLEARED"]
# How long an item may sit before it counts as stuck (days).
# Open items are measured from the day they were identified for turn-in;
# turned-in items from the turn-in date (waiting to be cleared from the books).
LIMITS = {"IDENTIFIED": 150, "INSPECTED": 150, "SCHEDULED": 150, "TURNED_IN": 120}


def status_summary(con):
    rows = dict((s, (n, v)) for s, n, v in con.execute(
        "SELECT status, COUNT(*), SUM(unit_value) FROM items GROUP BY status"))
    return [(s, *rows.get(s, (0, 0))) for s in ORDER]


def aging(con, as_of):
    stuck = []
    for item_id, serial, desc, value, holder, status, identified, turned_in in con.execute(
            "SELECT item_id, serial, description, unit_value, holder, status, "
            "date_identified, date_turned_in FROM items WHERE status != 'CLEARED'"):
        # Turned-in items age from the turn-in date; everything else from identification
        start = turned_in if status == "TURNED_IN" and turned_in else identified
        days = (as_of - date.fromisoformat(start)).days
        if days > LIMITS[status]:
            stuck.append((item_id, serial, desc, holder, status, days, value))
    return sorted(stuck, key=lambda r: -r[5])


def print_reports(summary, stuck):
    total_n = sum(r[1] for r in summary)
    total_v = sum(r[2] for r in summary)
    print("STATUS SUMMARY")
    print(f"  {'Status':<12}{'Items':>7}{'Value':>14}{'% of value':>12}")
    for status, n, v in summary:
        print(f"  {status:<12}{n:>7}{'$' + format(v, ','):>14}{v / total_v:>11.0%}")
    print(f"  {'TOTAL':<12}{total_n:>7}{'$' + format(total_v, ','):>14}\n")

    print(f"AGING: {len(stuck)} items past their time limit, ${sum(r[6] for r in stuck):,}")
    for status in ORDER[:-1]:
        group = [r for r in stuck if r[4] == status]
        if group:
            print(f"  {status:<12}{len(group):>4} items  (limit {LIMITS[status]} days, oldest {group[0][5]} days)")


def export_excel(path, summary, stuck, findings):
    from openpyxl import Workbook
    from openpyxl.styles import Font

    wb = Workbook()
    sheets = [
        ("Status Summary", ["Status", "Items", "Value ($)"], summary),
        ("Aging", ["Item", "Serial", "Description", "Holder", "Status", "Days in status", "Value ($)"], stuck),
        ("Discrepancies", ["Check", "ID", "Serial", "Detail", "Value ($)"], findings),
    ]
    for i, (title, header, rows) in enumerate(sheets):
        ws = wb.active if i == 0 else wb.create_sheet()
        ws.title = title
        ws.append(header)
        for cell in ws[1]:
            cell.font = Font(bold=True)
        for row in rows:
            ws.append(list(row))
        for col in ws.columns:  # rough column widths
            ws.column_dimensions[col[0].column_letter].width = max(len(str(c.value or "")) for c in col) + 2
    wb.save(path)
    print(f"\nExcel report saved to {path}")


def collect_findings(con, as_of):
    rows = []
    rows += [("A. Cleared but still on book", *r[:2], r[2], r[3]) for r in reconcile.check_cleared_still_on_book(con)]
    rows += [("B. No receipt, not inventoried 90+ days", *r[:2], r[2], r[3]) for r in reconcile.check_stale_no_receipt(con, as_of)]
    rows += [("C. Receipt serial matches no item", *r) for r in reconcile.check_receipt_typos(con)]
    rows += [("D. Duplicate serial", r[1], r[0], f"{r[2]} items share it", r[3]) for r in reconcile.check_duplicate_serials(con)]
    return rows


def main():
    ap = argparse.ArgumentParser(description="Status, aging and Excel reports.")
    ap.add_argument("--as-of", default="2026-12-01")
    ap.add_argument("--excel", help="save all reports to this .xlsx file")
    args = ap.parse_args()
    as_of = date.fromisoformat(args.as_of)

    con = sqlite3.connect(DB)
    summary = status_summary(con)
    stuck = aging(con, as_of)
    print_reports(summary, stuck)
    if args.excel:
        export_excel(args.excel, summary, stuck, collect_findings(con, as_of))
    con.close()


if __name__ == "__main__":
    main()