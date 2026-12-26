"""
Tests for Turn-in Tracker.

Each test run builds a fresh copy of the fake data in a temporary folder,
loads it, and checks that the tool finds exactly the errors the generator planted.

Run with:  pytest -v
"""
import sqlite3
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

from tracker import load, reconcile, reports

ROOT = Path(__file__).resolve().parent.parent
AS_OF = date(2026, 12, 1)


@pytest.fixture
def db(tmp_path, monkeypatch):
    """Generate sample data (seed 42), load it, and return an open database connection."""
    sample = tmp_path / "sample"
    subprocess.run([sys.executable, str(ROOT / "scripts" / "make_sample_data.py"),
                    "--items", "500", "--seed", "42", "--out", str(sample)],
                   check=True, capture_output=True)
    db_path = tmp_path / "tracker.db"
    monkeypatch.setattr(load, "DATA", sample)
    monkeypatch.setattr(load, "DB", db_path)
    load.load()
    con = sqlite3.connect(db_path)
    yield con
    con.close()


# ---------- loader ----------

def test_all_rows_loaded(db):
    assert db.execute("SELECT COUNT(*) FROM items").fetchone()[0] == 500
    assert db.execute("SELECT COUNT(*) FROM property_book").fetchone()[0] == 500


@pytest.mark.parametrize("change, reason", [
    ({"serial": ""}, "missing serial"),
    ({"unit_value": "-50"}, "value is not a positive whole number"),
    ({"status": "LOST"}, "unknown status 'LOST'"),
])
def test_bad_rows_are_rejected(change, reason):
    good = {"serial": "SN1234567", "unit_value": "5000", "status": "IDENTIFIED"}
    assert load.check_item(good) is None
    assert load.check_item({**good, **change}) == reason


# ---------- reconciliation: finds every planted error ----------

def test_finds_cleared_items_still_on_book(db):
    assert len(reconcile.check_cleared_still_on_book(db)) == 10


def test_finds_stale_items_with_no_receipt(db):
    assert len(reconcile.check_stale_no_receipt(db, AS_OF)) == 8


def test_finds_receipt_typos_and_suggests_real_serial(db):
    typos = reconcile.check_receipt_typos(db)
    assert len(typos) == 5
    assert all(detail.startswith("likely SN") for _, _, detail, _ in typos)


def test_finds_duplicate_serial(db):
    assert len(reconcile.check_duplicate_serials(db)) == 1


def test_normalize_fixes_letter_o_and_i():
    assert reconcile.normalize("SNO3I6738") == reconcile.normalize("SN0316738")


# ---------- reports ----------

def test_status_summary_adds_up(db):
    summary = reports.status_summary(db)
    assert sum(n for _, n, _ in summary) == 500
    assert [s for s, _, _ in summary] == reports.ORDER


def test_excel_export_has_three_sheets(db, tmp_path):
    from openpyxl import load_workbook
    path = tmp_path / "report.xlsx"
    reports.export_excel(path, reports.status_summary(db), reports.aging(db, AS_OF),
                         reports.collect_findings(db, AS_OF))
    wb = load_workbook(path)
    assert wb.sheetnames == ["Status Summary", "Aging", "Discrepancies"]
    assert wb["Discrepancies"].max_row == 25  # header + 24 findings