"""
make_sample_data.py - Generate FAKE equipment data for Turn-in-Tracker.

Creates three CSV files in data/sample/:
  items.csv            - equipment identified for turn-in, with status
  property_book.csv    - what the property book says the unit still holds
  turnin_receipts.csv  - receipts from the receiving activity

It deliberately plants errors so the reconciliation engine has something to find:
  - items turned in (receipt exists) but still on the property book
  - items on the book with no receipt and no inventory in 90+ days
  - serial number typos (letter O typed for the digit 0)
  - duplicate serial numbers

All data is invented. Never load real unit property data into this project.

Usage:  python scripts/make_sample_data.py --items 500 --seed 42
"""
import argparse
import csv
import random
from datetime import date, timedelta
from pathlib import Path

CATEGORIES = {
    "Radio Set": (1500, 9000),
    "Night Vision Device": (3000, 12000),
    "Generator 3kW": (6000, 15000),
    "Laptop Computer": (900, 2500),
    "Tool Kit, Aviation": (2000, 8000),
    "Tent, Modular": (4000, 11000),
    "Test Set, Electronic": (5000, 20000),
}
HOLDERS = ["1st PLT", "2nd PLT", "3rd PLT", "MAINT PLT", "HQ SEC"]
STATUSES = ["IDENTIFIED", "INSPECTED", "SCHEDULED", "TURNED_IN", "CLEARED"]
TODAY = date(2026, 12, 1)


def make_serial(rng):
    return "SN" + "".join(rng.choice("0123456789") for _ in range(7))


def build(n_items, rng):
    items, book, receipts = [], [], []
    used = set()
    for i in range(1, n_items + 1):
        serial = make_serial(rng)
        while serial in used:
            serial = make_serial(rng)
        used.add(serial)
        cat = rng.choice(list(CATEGORIES))
        low, high = CATEGORIES[cat]
        status = rng.choices(STATUSES, weights=[15, 15, 20, 25, 25])[0]
        identified = TODAY - timedelta(days=rng.randint(10, 200))
        turned_in = ""
        if status in ("TURNED_IN", "CLEARED"):
            turned_in = (identified + timedelta(days=rng.randint(5, 60))).isoformat()
        item_id = f"ITM{i:05d}"
        items.append({
            "item_id": item_id, "serial": serial, "description": cat,
            "unit_value": rng.randint(low, high), "holder": rng.choice(HOLDERS),
            "status": status, "date_identified": identified.isoformat(),
            "date_turned_in": turned_in,
        })
        # Normal case: cleared items are off the book; everything else is on it
        on_book = "no" if status == "CLEARED" else "yes"
        last_inv = TODAY - timedelta(days=rng.randint(1, 60))
        book.append({"item_id": item_id, "serial": serial, "on_book": on_book,
                     "last_inventory_date": last_inv.isoformat()})
        if turned_in:
            receipts.append({"receipt_id": f"RCPT{len(receipts) + 1:05d}", "serial": serial,
                             "date_received": turned_in, "receiving_activity": "DLA Disposition"})

    planted = {"turned_in_still_on_book": 0, "stale_no_receipt": 0, "serial_typo": 0, "duplicate_serial": 0}
    # 1. Cleared items whose book entry was never removed
    for row in rng.sample([b for b in book if b["on_book"] == "no"], k=max(1, n_items // 50)):
        row["on_book"] = "yes"
        planted["turned_in_still_on_book"] += 1
    # 2. Items still on the book, no receipt, not inventoried in 90+ days
    has_receipt = {r["serial"] for r in receipts}
    candidates = [b for b in book if b["on_book"] == "yes" and b["serial"] not in has_receipt]
    for row in rng.sample(candidates, k=max(1, n_items // 60)):
        row["last_inventory_date"] = (TODAY - timedelta(days=rng.randint(91, 300))).isoformat()
        planted["stale_no_receipt"] += 1
    # 3. Serial typos on receipts: the digit 0 typed as the letter O
    for row in rng.sample([r for r in receipts if "0" in r["serial"][2:]], k=max(1, n_items // 100)):
        row["serial"] = row["serial"][:2] + row["serial"][2:].replace("0", "O", 1)
        planted["serial_typo"] += 1
    # 4. A duplicate serial entered for a second item
    dup_src, dup_dst = rng.sample(items, 2)
    dup_dst["serial"] = dup_src["serial"]
    for b in book:
        if b["item_id"] == dup_dst["item_id"]:
            b["serial"] = dup_src["serial"]
    planted["duplicate_serial"] += 1
    return items, book, receipts, planted


def write_csv(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser(description="Generate fake turn-in tracker data.")
    ap.add_argument("--items", type=int, default=500)
    ap.add_argument("--seed", type=int, default=42, help="same seed = same data every run")
    ap.add_argument("--out", default="data/sample")
    args = ap.parse_args()

    rng = random.Random(args.seed)
    items, book, receipts, planted = build(args.items, rng)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    write_csv(out / "items.csv", items)
    write_csv(out / "property_book.csv", book)
    write_csv(out / "turnin_receipts.csv", receipts)
    print(f"Wrote {len(items)} items, {len(book)} book rows, {len(receipts)} receipts to {out}/")
    print("Planted errors:", planted)


if __name__ == "__main__":
    main()
