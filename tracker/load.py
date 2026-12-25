"""
load.py - Load the sample CSV files into a SQLite database.

Each row is checked before it is saved. Bad rows (missing serial,
negative value, unknown status) are rejected and listed, so nothing
bad slips into the database silently.

Usage:  python -m tracker.load
"""
import csv
import sqlite3
from pathlib import Path

DATA = Path("data/sample")
DB = Path("data/tracker.db")
STATUSES = {"IDENTIFIED", "INSPECTED", "SCHEDULED", "TURNED_IN", "CLEARED"}

SCHEMA = """
DROP TABLE IF EXISTS items;
DROP TABLE IF EXISTS property_book;
DROP TABLE IF EXISTS turnin_receipts;
CREATE TABLE items (
    item_id TEXT PRIMARY KEY, serial TEXT NOT NULL, description TEXT,
    unit_value INTEGER, holder TEXT, status TEXT,
    date_identified TEXT, date_turned_in TEXT
);
CREATE TABLE property_book (
    item_id TEXT, serial TEXT NOT NULL, on_book TEXT, last_inventory_date TEXT
);
CREATE TABLE turnin_receipts (
    receipt_id TEXT PRIMARY KEY, serial TEXT NOT NULL,
    date_received TEXT, receiving_activity TEXT
);
"""


def read_csv(name):
    with open(DATA / name, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def check_item(row):
    """Return a reason the row is bad, or None if it is fine."""
    if not row["serial"].strip():
        return "missing serial"
    if not row["unit_value"].isdigit():
        return "value is not a positive whole number"
    if row["status"] not in STATUSES:
        return f"unknown status {row['status']!r}"
    return None


def load():
    con = sqlite3.connect(DB)
    con.executescript(SCHEMA)

    rejected = []
    good_items = []
    for row in read_csv("items.csv"):
        problem = check_item(row)
        if problem:
            rejected.append((row["item_id"], problem))
        else:
            good_items.append(row)

    con.executemany(
        "INSERT INTO items VALUES (:item_id, :serial, :description, :unit_value, "
        ":holder, :status, :date_identified, :date_turned_in)", good_items)
    con.executemany(
        "INSERT INTO property_book VALUES (:item_id, :serial, :on_book, :last_inventory_date)",
        read_csv("property_book.csv"))
    con.executemany(
        "INSERT INTO turnin_receipts VALUES (:receipt_id, :serial, :date_received, :receiving_activity)",
        read_csv("turnin_receipts.csv"))
    con.commit()

    for table in ("items", "property_book", "turnin_receipts"):
        count = con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"{table:<16} {count:>5} rows loaded")
    print(f"rejected items   {len(rejected):>5}")
    for item_id, problem in rejected:
        print(f"  {item_id}: {problem}")
    con.close()
    print(f"Database saved to {DB}")


if __name__ == "__main__":
    load()