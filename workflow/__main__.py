"""Print an inventory of the bundled synthetic tables."""
import csv
from pathlib import Path

FIXTURES = Path(__file__).resolve().parents[1] / "data" / "synthetic"
TABLES = ("customers", "orders", "order_items", "order_payments", "order_reviews")


def inventory():
    counts = {}
    for table in TABLES:
        with (FIXTURES / f"olist_{table}_dataset.csv").open(encoding="utf-8", newline="") as stream:
            counts[table] = sum(1 for _ in csv.DictReader(stream))
    return counts


if __name__ == "__main__":
    print("Synthetic fixture inventory")
    for name, count in inventory().items():
        print(f"{name}: {count}")
