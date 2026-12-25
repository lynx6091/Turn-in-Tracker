"""
reconcile.py - Compare items, property book and turn-in receipts and
report every discrepancy with its dollar value.

Checks:
  A. Marked CLEARED but still on the property book
  B. On the book, no turn-in receipt, not inventoried in 90+ days
  C. Receipt serial matches no item (likely a typo) - suggests the right serial
  D. The same serial number used by more than one item

Run python -m tracker.load first.
Usage:  python -m tracker.reconcile
        python -m tracker.reconcile --as-of 2026-12-01 --csv data/discrepancies.csv
"""
import argparse
import csv
import sqlite3
from datetime import date

DB = "data/tracker.db"


def normalize(serial):
    """Undo the most common typing mistakes: letter O for zero, letter I for one."""
    return serial.upper().replace("O", "0").replace("I", "1")


def check_cleared_still_on_book(con):
    return con.execute("""
        SELECT i.item_id, i.serial, i.description, i.unit_value
        FROM items i JOIN property_book b ON b.item_id = i.item_id
        WHERE i.status = 'CLEARED' AND b.on_book = 'yes'
    """).fetchall()


def check_stale_no_receipt(con, as_of, days=90):
    rows = con.execute("""
        SELECT i.item_id, i.serial, i.description, i.unit_value, b.last_inventory_date
        FROM items i JOIN property_book b ON b.item_id = i.item_id
        WHERE b.on_book = 'yes'
          AND i.serial NOT IN (SELECT serial FROM turnin_receipts)
    """).fetchall()
    return [r[:4] for r in rows
            if (as_of - date.fromisoformat(r[4])).days > days]


def check_receipt_typos(con):
    item_serials = {s for (s,) in con.execute("SELECT serial FROM items")}
    by_normal = {normalize(s): s for s in item_serials}
    found = []
    for receipt_id, serial in con.execute("SELECT receipt_id, serial FROM turnin_receipts"):
        if serial in item_serials:
            continue
        guess = by_normal.get(normalize(serial))
        value = None
        if guess:
            value = con.execute("SELECT unit_value FROM items WHERE serial = ?", (guess,)).fetchone()[0]
        found.append((receipt_id, serial, f"likely {guess}" if guess else "no match", value or 0))
    return found


def check_duplicate_serials(con):
    return con.execute("""
        SELECT serial, GROUP_CONCAT(item_id, ', '), COUNT(*), SUM(unit_value)
        FROM items GROUP BY serial HAVING COUNT(*) > 1
    """).fetchall()


def main():
    ap = argparse.ArgumentParser(description="Reconcile items, property book and receipts.")
    ap.add_argument("--as-of", default="2026-12-01", help="date the check is run against (YYYY-MM-DD)")
    ap.add_argument("--csv", help="also write every discrepancy to this CSV file")
    args = ap.parse_args()
    as_of = date.fromisoformat(args.as_of)

    con = sqlite3.connect(DB)
    report = []  # (check, id, serial, detail, value)

    for item_id, serial, desc, value in check_cleared_still_on_book(con):
        report.append(("A. Cleared but still on book", item_id, serial, desc, value))
    for item_id, serial, desc, value in check_stale_no_receipt(con, as_of):
        report.append(("B. No receipt, not inventoried 90+ days", item_id, serial, desc, value))
    for receipt_id, serial, detail, value in check_receipt_typos(con):
        report.append(("C. Receipt serial matches no item", receipt_id, serial, detail, value))
    for serial, ids, count, value in check_duplicate_serials(con):
        report.append(("D. Duplicate serial", ids, serial, f"{count} items share it", value))
    con.close()

    print(f"Reconciliation as of {as_of}\n")
    for check in sorted({r[0] for r in report}):
        rows = [r for r in report if r[0] == check]
        print(f"{check}: {len(rows)} found, ${sum(r[4] for r in rows):,} at stake")
        for _, rid, serial, detail, value in rows:
            print(f"    {rid:<18} {serial:<11} {detail:<28} ${value:,}")
        print()
    print(f"TOTAL: {len(report)} discrepancies, ${sum(r[4] for r in report):,} at stake")

    if args.csv:
        with open(args.csv, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["check", "id", "serial", "detail", "value"])
            w.writerows(report)
        print(f"Written to {args.csv}")


if __name__ == "__main__":
    main()