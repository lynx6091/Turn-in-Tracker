# Turn-in Tracker
![tests](https://github.com/lynx6091/Turn-in-Tracker/actions/workflows/tests.yml/badge.svg)

A Python tool that tracks equipment through the turn-in process and automatically
reconciles three data sources (an item list, the property book, and turn-in receipts)
to find accountability gaps and the dollar value at stake.

It was inspired by tracking work I did on a brigade equipment divestment team, where
equipment, property records and receipts often disagreed. This project recreates that
idea with **entirely fake data**: no real unit, property or personnel information.

## What it does

| Step | Module | Result |
| --- | --- | --- |
| 1. Generate data | `scripts/make_sample_data.py` | 500 fake items, a property book and receipts, with 24 errors planted on purpose |
| 2. Load and validate | `tracker/load.py` | Loads CSVs into SQLite and rejects bad rows (missing serial, negative value, unknown status) |
| 3. Reconcile | `tracker/reconcile.py` | Runs four discrepancy checks and totals the dollar value of each |
| 4. Report | `tracker/reports.py` | Status summary, aging report, and a three-sheet Excel export |

### The four reconciliation checks

- **A. Cleared but still on book:** item marked cleared, but the property book still shows it, so the books overstate what the unit holds
- **B. No receipt, not inventoried in 90+ days:** possible loss that needs investigation
- **C. Receipt serial matches no item:** usually a typing error, such as the letter O for the digit 0; the tool suggests the likely correct serial
- **D. Duplicate serial:** two items recorded with the same serial number

## Sample output

```
$ python -m tracker.reconcile
A. Cleared but still on book: 10 found, $71,566 at stake
B. No receipt, not inventoried 90+ days: 8 found, $75,154 at stake
C. Receipt serial matches no item: 5 found, $44,628 at stake
    RCPT00105          SNO306738   likely SN0306738             $11,255
D. Duplicate serial: 1 found, $15,531 at stake

TOTAL: 24 discrepancies, $206,879 at stake
```

The tool finds all 24 errors planted by the data generator.

```
$ python -m tracker.reports --excel data/turnin_report.xlsx
STATUS SUMMARY
  Status        Items         Value  % of value
  IDENTIFIED       62      $471,808        13%
  INSPECTED        87      $601,071        17%
  SCHEDULED       103      $699,005        20%
  TURNED_IN       122      $839,136        24%
  CLEARED         126      $935,500        26%
  TOTAL           500    $3,546,520

AGING: 96 items past their time limit, $659,743
```

## Quick start

Open this repository in **GitHub Codespaces** (green **Code** button → **Codespaces**), or clone it and run locally with Python 3.10+.

```bash
pip install -r requirements.txt
python scripts/make_sample_data.py        # generate fake data
python -m tracker.load                    # load into SQLite with validation
python -m tracker.reconcile               # find discrepancies
python -m tracker.reports --excel data/turnin_report.xlsx
```

## Project structure

```
scripts/make_sample_data.py   fake data generator with planted errors
tracker/load.py               CSV to SQLite loader with row validation
tracker/reconcile.py          four discrepancy checks
tracker/reports.py            status, aging and Excel reports
data/sample/                  generated CSV files
```

## Design decisions

- **SQLite:** a real relational database with no server to install; SQL joins correlate the three data sources
- **Validate before saving:** bad rows are rejected and listed rather than silently stored
- **Fixed random seed:** the generator produces the same data every run, so results are repeatable and testable
- **Reuse, not copy:** the reports call the same checks as the reconciliation, so a fix in one place applies everywhere

## How this maps to cyber operations

| This project | Cyber equivalent |
| --- | --- |
| Accurate equipment inventory | Asset inventory, the foundation of network defense (CIS Control 1) |
| Correlating three data sources with joins | Correlating logs in a SIEM such as Elastic or Security Onion |
| Matching mistyped serials (O vs 0) | Detecting look-alike usernames and domains |
| Rejecting bad input | Input validation |
| Aging report on stuck items | Tracking unresolved alerts and patch compliance |

## Roadmap

- [x] Unit tests with pytest, run automatically by GitHub Actions
- [ ] Streamlit dashboard
- [ ] Status-change history (audit trail)

## Data notice

All data in this repository is generated. Never load real unit property, serial number
or personnel data into this project.

## License

MIT  

