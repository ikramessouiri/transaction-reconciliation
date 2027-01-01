import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from reconcile import ROOT, compare, compare_sql, load_csv, make_report

ROW = dict(transaction_id="A", date="2026-12-01", amount_minor_units=7500, currency="MAD")


class ReconciliationTests(unittest.TestCase):
    def check(self, source, target, expected):
        self.assertEqual(compare(source, target), expected)
        self.assertEqual(compare_sql(source, target), expected)

    def test_identical(self):
        self.check([ROW], [ROW], [])

    def test_missing(self):
        self.check([ROW], [], [("A", "missing")])

    def test_unexpected(self):
        self.check([], [ROW], [("A", "unexpected")])

    def test_duplicate(self):
        self.check([ROW], [ROW, ROW], [("A", "duplicate_target")])

    def test_duplicates_on_both_sides(self):
        changed = dict(ROW, currency="EUR")
        self.check([ROW, ROW], [changed, changed],
                   [("A", "duplicate_source"), ("A", "duplicate_target")])

    def test_amount(self):
        self.check([ROW], [dict(ROW, amount_minor_units=7900)], [("A", "amount_minor_units")])

    def test_date(self):
        self.check([ROW], [dict(ROW, date="2026-12-02")], [("A", "date")])

    def test_currency(self):
        self.check([ROW], [dict(ROW, currency="EUR")], [("A", "currency")])

    def test_equal_row_counts_can_hide_errors(self):
        other = dict(ROW, transaction_id="B")
        self.check([ROW, other], [ROW, ROW], [("A", "duplicate_target"), ("B", "missing")])

    def test_invalid_csv(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "bad.csv"
            for line in [",2026-01-01,100,MAD", "A,2026-02-30,100,MAD",
                         "A,2026-01-01,1.5,MAD", "A,2026-01-01,100,M1D",
                         "A,2026-01-01,100"]:
                with self.subTest(line=line):
                    path.write_text("transaction_id,date,amount_minor_units,currency\n" + line,
                                    encoding="utf-8")
                    with self.assertRaises(ValueError):
                        load_csv(path)

    def test_sample_report(self):
        report = make_report(load_csv(ROOT / "data" / "source.csv"), load_csv(ROOT / "data" / "target.csv"))
        self.assertEqual(report["issue_count"], 4)
        self.assertEqual(report["affected_ids"], 4)
        self.assertEqual(report["details"][0], {
            "transaction_id": "T003", "issue": "amount_minor_units",
            "source_value": 7500, "target_value": 7900,
        })

    def test_multiple_changed_fields(self):
        changed = dict(ROW, amount_minor_units=7900, date="2026-12-02", currency="EUR")
        self.check([ROW], [changed], [
            ("A", "amount_minor_units"), ("A", "currency"), ("A", "date")
        ])

    def test_duplicate_source_without_target(self):
        self.check([ROW, ROW], [], [("A", "duplicate_source"), ("A", "missing")])

    def test_invalid_header_and_integer_range(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "bad.csv"
            for content in [
                "transaction_id,date,amount,currency\nA,2026-01-01,100,MAD\n",
                "transaction_id,date,amount_minor_units,currency\nA,2026-01-01,9223372036854775808,MAD\n",
            ]:
                with self.subTest(content=content):
                    path.write_text(content, encoding="utf-8")
                    with self.assertRaises(ValueError):
                        load_csv(path)
