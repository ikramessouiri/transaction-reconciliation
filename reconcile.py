"""Compare two CSV transaction extracts with Python and SQLite."""

import argparse
import csv
import json
import sqlite3
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent
FIELDS = ["date", "amount_minor_units", "currency"]
COLUMNS = ["transaction_id"] + FIELDS


def load_csv(path):
    """Read and validate the transaction CSV before comparison."""
    rows = []
    with open(path, encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file, strict=True)
        if reader.fieldnames != COLUMNS:
            raise ValueError(f"{path}: expected columns {COLUMNS}")

        for row in reader:
            where = f"{path}, line {reader.line_num}"
            if None in row or None in row.values():
                raise ValueError(f"{where}: wrong number of columns")
            if not row["transaction_id"].strip():
                raise ValueError(f"{where}: empty transaction ID")

            try:
                day = date.fromisoformat(row["date"])
                if day.isoformat() != row["date"]:
                    raise ValueError
            except ValueError:
                raise ValueError(f"{where}: expected a valid YYYY-MM-DD date") from None

            amount = row["amount_minor_units"]
            if not amount.isascii() or not amount.removeprefix("-").isdigit():
                raise ValueError(f"{where}: expected an integer amount")
            row["amount_minor_units"] = int(amount)
            if not -(2**63) <= row["amount_minor_units"] < 2**63:
                raise ValueError(f"{where}: amount outside SQLite integer range")

            currency = row["currency"]
            if not (len(currency) == 3 and currency.isascii()
                    and currency.isalpha() and currency.isupper()):
                raise ValueError(f"{where}: expected a currency like MAD")
            rows.append(row)
    return rows


def group_by_id(rows):
    groups = {}
    for row in rows:
        key = row["transaction_id"]
        groups.setdefault(key, []).append(row)
    return groups


def compare(source, target):
    """Find issues by transaction ID without matching duplicate rows."""
    left = group_by_id(source)
    right = group_by_id(target)
    issues = []

    for key in sorted(left.keys() | right.keys()):
        a = left.get(key, [])
        b = right.get(key, [])
        if not a:
            issues.append((key, "unexpected"))
        if not b:
            issues.append((key, "missing"))
        if len(a) > 1:
            issues.append((key, "duplicate_source"))
        if len(b) > 1:
            issues.append((key, "duplicate_target"))

        # Only compare values when there is one possible match.
        if len(a) == 1 and len(b) == 1:
            for field in FIELDS:
                if a[0][field] != b[0][field]:
                    issues.append((key, field))
    return sorted(issues)


def compare_sql(source, target):
    """Run the equivalent SQL checks in an in-memory SQLite database."""
    db = sqlite3.connect(":memory:")
    try:
        for table, rows in [("source", source), ("target", target)]:
            db.execute(f"""CREATE TABLE {table} (
                transaction_id TEXT, date TEXT, amount_minor_units INTEGER, currency TEXT
            )""")
            db.executemany(f"""INSERT INTO {table} VALUES
                (:transaction_id, :date, :amount_minor_units, :currency)""", rows)
        query = (ROOT / "checks.sql").read_text(encoding="utf-8")
        return db.execute(query).fetchall()
    finally:
        db.close()


def make_report(source, target):
    """Cross-check Python and SQL results and build the JSON report."""
    issues = compare(source, target)
    if issues != compare_sql(source, target):
        raise RuntimeError("Python and SQL found different issues")

    left = group_by_id(source)
    right = group_by_id(target)
    details = []
    for key, issue in issues:
        a = left.get(key, [])
        b = right.get(key, [])
        item = {"transaction_id": key, "issue": issue}
        if issue in FIELDS:
            item.update(source_value=a[0][issue], target_value=b[0][issue])
        else:
            item.update(source_rows=len(a), target_rows=len(b))
        details.append(item)

    return {
        "source_rows": len(source),
        "target_rows": len(target),
        "affected_ids": len({key for key, issue in issues}),
        "issue_count": len(issues),
        "by_issue": Counter(issue for key, issue in issues),
        "details": details,
    }


def main():
    parser = argparse.ArgumentParser(description="Reconcile two transaction CSV files.")
    parser.add_argument("--source", type=Path, default=ROOT / "data" / "source.csv")
    parser.add_argument("--target", type=Path, default=ROOT / "data" / "target.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "report.json")
    args = parser.parse_args()
    if args.output.resolve() in {args.source.resolve(), args.target.resolve()}:
        parser.error("Output must not overwrite either input CSV.")

    try:
        report = make_report(load_csv(args.source), load_csv(args.target))
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    except (ValueError, csv.Error, OSError, RuntimeError) as error:
        raise SystemExit(str(error)) from None

    print(f"Python and SQLite agree. {report['issue_count']} issues. See {args.output}")


if __name__ == "__main__":
    main()
