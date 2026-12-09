import csv
import subprocess
import sys
import unittest
from pathlib import Path

from workflow.__main__ import FIXTURES, inventory


def rows(table):
    with (FIXTURES / f"olist_{table}_dataset.csv").open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


class BootstrapTests(unittest.TestCase):
    def test_inventory(self):
        self.assertEqual(inventory(), dict(customers=2, orders=2, order_items=3,
                                           order_payments=3, order_reviews=1))

    def test_fixture_links(self):
        customers = {r["customer_id"] for r in rows("customers")}
        orders = rows("orders")
        self.assertTrue(all(r["customer_id"] in customers for r in orders))
        order_ids = {r["order_id"] for r in orders}
        for table in ("order_items", "order_payments", "order_reviews"):
            with self.subTest(table=table):
                self.assertTrue(all(r["order_id"] in order_ids for r in rows(table)))

    def test_entry_point(self):
        run = subprocess.run([sys.executable, "-m", "workflow"], check=True,
                             cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True)
        self.assertIn("Synthetic fixture inventory", run.stdout)
        self.assertIn("orders: 2", run.stdout)
