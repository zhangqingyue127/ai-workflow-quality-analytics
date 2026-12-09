import csv
import shutil
import tempfile
import unittest
from pathlib import Path

from workflow.__main__ import FIXTURES
from workflow.quality import KEYS, audit


class QualityTests(unittest.TestCase):
    def test_clean_fixture(self):
        results = audit(FIXTURES)
        self.assertEqual([r.flagged for r in results], [0] * 18)
        self.assertTrue(all(r.checked for r in results))
        self.assertEqual(results[11].checked, 1)
        self.assertEqual(results[17].checked, 2)

    def test_injected_defects(self):
        cases = [(table, None, None) for table in KEYS] + [
            ("orders", "customer_id", "missing"),
            ("order_items", "order_id", "missing"),
            ("order_payments", "order_id", "missing"),
            ("order_reviews", "order_id", "missing"),
            ("orders", "order_status", "unexpected"),
            ("orders", "order_purchase_timestamp", "2018-02-30"),
            ("orders", "order_delivered_customer_date", ""),
            ("orders", "order_delivered_customer_date", "2017-01-01 00:00:00"),
            ("order_reviews", "review_score", "6"),
            ("order_items", "price", "-0.01"),
            ("order_items", "freight_value", "NaN"),
            ("order_payments", "payment_value", "bad"),
            ("order_payments", "payment_value", "12.02"),
        ]
        for rule, (table, column, value) in enumerate(cases):
            with self.subTest(rule=rule + 1), tempfile.TemporaryDirectory() as tmp:
                directory = Path(tmp)
                shutil.copytree(FIXTURES, directory, dirs_exist_ok=True)
                path = directory / f"olist_{table}_dataset.csv"
                with path.open(encoding="utf-8", newline="") as stream:
                    rows = list(csv.DictReader(stream))
                if column:
                    rows[0][column] = value
                else:
                    rows.append(rows[0].copy())
                with path.open("w", encoding="utf-8", newline="") as stream:
                    writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
                    writer.writeheader()
                    writer.writerows(rows)
                self.assertEqual(audit(directory)[rule].flagged, 1)
