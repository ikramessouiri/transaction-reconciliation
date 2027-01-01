# Transaction Reconciliation with Python & SQLite

A small data-quality project to identify discrepancies between two transaction CSV extracts.

## Why this project?

Two systems can report the same number of rows while containing different records. An identical row count is therefore not enough to prove that a transfer succeeded. This project compares records using a stable transaction ID.

The example is inspired by data-quality and reconciliation problems in CRM, banking and payment systems. All records are fictional. It is a practice project, not a production payment or fraud detection system.

## What it checks

| Check | Description |
| --- | --- |
| Missing | A transaction appears in the source but not the target. |
| Unexpected | A transaction appears in the target but not the source. |
| Duplicate | An ID occurs multiple times on either side. |
| Amount | The amount differs for a unique matching ID. |
| Date | The transaction date changed. |
| Currency | The currency code changed. |

The CSV loader also rejects incorrect headers, missing fields, empty IDs, invalid dates, malformed amounts and invalid currency-code formats.

## How it works

```text
source.csv + target.csv
          |
    Validate input
          |
  Group by transaction ID
          |
   Python comparison
          |
  SQLite comparison
          |
   Do results agree?
          |
      JSON report
```

Duplicates are flagged before field-level comparisons. The Python and SQL implementations produce the same sorted list of issues; the program stops if they disagree.

Amounts use integer minor units (for example, 7500 MAD centimes = 75.00 MAD) to avoid floating-point rounding problems. The currency field is checked for an uppercase three-letter format; it is not checked against a full currency registry.

## Run locally

**Requirements:** Python 3.9 or newer. No external packages or database server are required.

From the repository folder:

```bash
python reconcile.py
python -m unittest discover -s tests -v
```

The first command uses the two example CSV files and generates `report.json`. To compare other files:

```bash
python reconcile.py --source data/source.csv --target data/target.csv --output my_report.json
```

On systems where Python is named `python3`, use `python3` instead.

## Example result

| Transaction ID | Issue | Source | Target |
| --- | --- | --- | --- |
| T003 | Amount changed | 7500 | 7900 |
| T004 | Duplicate target ID | 1 row | 2 rows |
| T005 | Missing transaction | 1 row | 0 rows |
| T007 | Unexpected transaction | 0 rows | 1 row |

The sample contains **6 source rows, 7 target rows, 4 affected IDs and 4 issues**. The exact output is in [examples/report.json](examples/report.json).

## Project files

```text
transaction-reconciliation/
├── data/
│   ├── source.csv
│   └── target.csv
├── examples/
│   └── report.json
├── tests/
│   ├── __init__.py
│   └── test_reconcile.py
├── .gitignore
├── checks.sql
├── reconcile.py
└── README.md
```

- `reconcile.py`: input validation, Python comparison, SQLite cross-check and report.
- `checks.sql`: SQL implementation using grouped counts, joins and a union of detected issues.
- `tests/`: unit tests for reconciliation, invalid input and the sample report.
- `data/`: fictional CSV extracts.
- `examples/`: reproducible sample JSON output.

## Limitations and next steps

- This example compares full CSV snapshots in memory, not streaming or high-volume production data.
- IDs are exact string matches; a duplicate ID prevents an unambiguous value comparison.
- A matching amount, date and currency does not establish that every business attribute is correct.
- Future improvements could include CSV exception reports, configurable additional fields and larger test datasets.

## Project context

Ikram Es-Souiri · Data quality, Python, SQL and integration.

The supplied implementation, SQL and original tests are retained. AI assistance was used to organize the repository, polish the documentation and CLI, and add a few edge-case tests. The input CSVs are fictional examples. No employer data or source code is included.
