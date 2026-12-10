"""Audit an Olist snapshot and render a Markdown evidence table."""
import argparse
import csv
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path


KEYS = {
    "customers": ("customer_id",),
    "orders": ("order_id",),
    "order_items": ("order_id", "order_item_id"),
    "order_payments": ("order_id", "payment_sequential"),
    "order_reviews": ("order_id", "review_id"),
}
FIELDS = {
    "customers": (),
    "orders": ("customer_id", "order_status", "order_purchase_timestamp", "order_delivered_customer_date"),
    "order_items": ("price", "freight_value"),
    "order_payments": ("payment_value",),
    "order_reviews": ("review_score",),
}
STATUSES = set("created approved invoiced processing shipped delivered unavailable canceled".split())
LABELS = (
    *(f"{table} key present and unique ({', '.join(keys)})" for table, keys in KEYS.items()),
    "Order references customer", "Item references order", "Payment references order",
    "Review references order", "Known order status", "Valid purchase timestamp",
    "Actual delivery timestamp valid when present and required if delivered",
    "Actual delivery on or after purchase", "Integer review score from 1 to 5",
    "Nonnegative item price", "Nonnegative freight", "Nonnegative payment",
    "Item and freight total matches payment total within BRL 0.01",
)


@dataclass
class Check:
    capture: bool = False
    checked: int = 0
    flagged: int = 0
    examples: list = field(default_factory=list)

    def record(self, ok, key):
        self.checked += 1
        if not ok:
            self.flagged += 1
            if self.capture or len(self.examples) < 3:
                self.examples.append(key)


def money(value):
    try:
        number = Decimal(value)
        if number.is_finite() and number >= 0:
            return number
    except InvalidOperation:
        pass
    return None


def timestamp(value):
    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None


def audit(directory, capture=False):
    checks = [Check(capture=capture) for _ in LABELS]
    seen = {table: set() for table in KEYS}
    totals = {table: defaultdict(Decimal) for table in ("order_items", "order_payments")}
    invalid_totals = set()
    counts = Counter()
    for index, (table, keys) in enumerate(KEYS.items()):
        path = directory / f"olist_{table}_dataset.csv"
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream, strict=True)
            headers = reader.fieldnames or []
            required = set(keys + FIELDS[table])
            if len(set(headers)) != len(headers) or required.difference(headers):
                raise ValueError(f"{path.name}: duplicate or missing required columns")
            for line, raw in enumerate(reader, 2):
                if None in raw or None in raw.values():
                    raise ValueError(f"{path.name}: malformed CSV record {line}")
                row = {name: raw[name].strip() for name in required}
                key = tuple(row[k] for k in keys)
                example = "/".join(key) or f"record {line}"
                checks[index].record(all(key) and key not in seen[table], example)
                if all(key):
                    seen[table].add(key)
                counts[table] += 1
                if table == "customers":
                    continue
                order = row["order_id"]
                if table == "orders":
                    checks[5].record((row["customer_id"],) in seen["customers"], example)
                    status = row["order_status"]
                    checks[9].record(status in STATUSES, example)
                    bought = timestamp(row["order_purchase_timestamp"])
                    checks[10].record(bought is not None, example)
                    actual = row["order_delivered_customer_date"]
                    delivered = timestamp(actual) if actual else None
                    if actual or status == "delivered":
                        checks[11].record(delivered is not None, example)
                    if bought and delivered:
                        checks[12].record(delivered >= bought, example)
                    continue
                checks[index + 4].record((order,) in seen["orders"], example)
                if table == "order_reviews":
                    checks[13].record(row["review_score"] in {"1", "2", "3", "4", "5"}, example)
                    continue
                fields = (("payment_value", 16),) if table == "order_payments" else (("price", 14), ("freight_value", 15))
                for name, rule in fields:
                    value = money(row[name])
                    checks[rule].record(value is not None, example)
                    if value is None:
                        invalid_totals.add(order)
                    else:
                        totals[table][order] += value
        if not counts[table]:
            raise ValueError(f"{path.name}: empty table")
    items, payments = totals["order_items"], totals["order_payments"]
    eligible = (items.keys() & payments.keys()) - invalid_totals
    for (order,) in sorted(seen["orders"]):
        if order in eligible:
            checks[17].record(abs(items[order] - payments[order]) <= Decimal("0.01"), order)
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    checks = audit(args.directory)
    lines = [f"# Data quality audit — {args.directory.name}", "",
             "| Rule | Check | Checked | Flagged | Flagged % | Example keys (up to 3) |",
             "| --- | --- | ---: | ---: | ---: | --- |"]
    for i, (label, result) in enumerate(zip(LABELS, checks), 1):
        rate = f"{100 * result.flagged / result.checked:.4f}" if result.checked else "n/a"
        lines.append(f"| Q{i:02} | {label} | {result.checked} | {result.flagged} | {rate} | {', '.join(result.examples)} |")
    report = "\n".join(lines) + "\n"
    if args.report:
        args.report.write_text(report, encoding="utf-8")
    else:
        print(report, end="")


if __name__ == "__main__":
    main()
