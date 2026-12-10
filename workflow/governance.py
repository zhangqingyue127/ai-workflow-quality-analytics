"""Produce masked quality queues from the exact V1 rules on a versioned source."""

import csv
import hashlib
import shutil
from collections import defaultdict
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from workflow.ledger import fingerprint
from workflow.quality import KEYS, LABELS, audit, timestamp

ROOT = Path(__file__).resolve().parents[1]


def snapshot(directory):
    hashes = []
    for table in sorted(KEYS):
        path = directory / f"olist_{table}_dataset.csv"
        with path.open("rb") as stream:
            hashes.append(
                (path.name, hashlib.file_digest(stream, "sha256").hexdigest())
            )
    return hashlib.sha256("".join(v for _, v in sorted(hashes)).encode()).hexdigest()


def generate(directory, demo=False):
    if demo:
        with TemporaryDirectory() as tmp:
            copy = Path(tmp) / "input"
            shutil.copytree(ROOT / "data/synthetic", copy)
            path = copy / "olist_orders_dataset.csv"
            path.write_text(
                path.read_text().replace("2018-01-08 11:00:00", ""), encoding="utf-8"
            )
            path = copy / "olist_order_payments_dataset.csv"
            path.write_text(
                path.read_text().replace("12.00", "18.00"), encoding="utf-8"
            )
            return generate(copy)
    source = snapshot(directory)
    checks = audit(directory, capture=True)
    issues = []
    amounts = defaultdict(lambda: [Decimal(0), Decimal(0)])
    dates = {}

    def rows(table):
        with (directory / f"olist_{table}_dataset.csv").open(
            encoding="utf-8-sig", newline=""
        ) as stream:
            yield from csv.DictReader(stream)

    q12 = set(checks[11].examples)
    q18 = set(checks[17].examples)
    for row in rows("orders"):
        if row["order_id"] in q12:
            dates[row["order_id"]] = dict(
                status=row["order_status"],
                delivery=row["order_delivered_customer_date"] or None,
            )
    for table in ["order_items", "order_payments"]:
        for row in rows(table):
            if row["order_id"] in q18:
                if table == "order_items":
                    amounts[row["order_id"]][0] += Decimal(row["price"]) + Decimal(
                        row["freight_value"]
                    )
                else:
                    amounts[row["order_id"]][1] += Decimal(row["payment_value"])
    matrix = []
    for index, (label, check) in enumerate(zip(LABELS, checks), 1):
        rule = f"Q{index:02}"
        severity = (
            "critical"
            if index <= 9
            else "high"
            if index in (11, 12, 13, 18)
            else "medium"
        )
        metric = (
            "order grain / coverage"
            if index <= 10
            else "delivery"
            if index <= 13
            else "review"
            if index == 14
            else "payments"
        )
        matrix.append(
            dict(
                rule=rule,
                table=(
                    list(KEYS)[index - 1]
                    if index <= 5
                    else {
                        6: "orders",
                        7: "order_items",
                        8: "order_payments",
                        9: "order_reviews",
                        14: "order_reviews",
                        15: "order_items",
                        16: "order_items",
                        17: "order_payments",
                        18: "orders/items/payments",
                    }.get(index, "orders")
                ),
                expectation=label,
                severity=severity,
                kpi=metric,
                checked=check.checked,
                flagged=check.flagged,
            )
        )
        for seq, key in enumerate(check.examples):
            observed = {"finding": "failed row-level rule"}
            if index == 12:
                observed = dates.get(key, observed)
            if index == 18:
                goods, paid = amounts[key]
                observed = dict(
                    items_plus_freight=str(goods),
                    payment=str(paid),
                    difference=str(paid - goods),
                )
            masked = fingerprint(key)[:16]
            # Q01 concerns customers; other primary/foreign key examples start with the order id.
            order_ref = (
                fingerprint(key.split("/")[0])[:16]
                if index != 1 and not key.startswith("record ")
                else None
            )
            issues.append(
                dict(
                    id=fingerprint([source, rule, seq, key])[:24],
                    rule=rule,
                    severity=severity,
                    kpi=metric,
                    ref=masked,
                    order_ref=order_ref,
                    expectation=label,
                    observed=observed,
                )
            )
    eligible = valid = late = 0
    for row in rows("orders"):
        if row["order_status"] != "delivered":
            continue
        eligible += 1
        bought, arrived, promised = (
            timestamp(row[k])
            for k in (
                "order_purchase_timestamp",
                "order_delivered_customer_date",
                "order_estimated_delivery_date",
            )
        )
        if (
            bought
            and arrived
            and promised
            and arrived >= bought
            and promised.date() >= bought.date()
        ):
            valid += 1
            late += arrived.date() > promised.date()
    delivery = dict(delivered=eligible, eligible=valid, late=late)
    version = fingerprint(
        [
            source,
            Path(__file__).with_name("quality.py").read_bytes().hex(),
            matrix,
            issues,
            delivery,
        ]
    )
    return dict(
        source=source, version=version, matrix=matrix, issues=issues, delivery=delivery
    )
