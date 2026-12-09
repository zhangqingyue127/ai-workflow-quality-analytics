"""Materialize an order-grain DuckDB snapshot and summarize delivery outcomes."""
import argparse
import hashlib
from pathlib import Path

import duckdb

from workflow.quality import KEYS

ROOT = Path(__file__).resolve().parents[1]
OLIST_ID = "806b872d95674ca01a99442c53eba9858e85fa843cb3a0310833bacce4607a4d"
FIXTURE_ID = "dd36009a1fb8754a1f69738bd4246e37583dafcaf856ef2a542067384d59b413"
SUMMARY = """
SELECT CASE WHEN late THEN 'late' ELSE 'on time' END AS outcome,
       count(*) AS orders, count(score) AS reviewed, round(avg(score), 3) AS mean_score,
       round(100 * avg((score <= 2)::INT), 2) AS low_score_pct
FROM order_facts WHERE late IS NOT NULL GROUP BY late ORDER BY late
"""


def build(directory, database):
    database.parent.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(database)) as conn:
        conn.execute("BEGIN")
        hashes = []
        for table in sorted(KEYS):
            source = directory / f"olist_{table}_dataset.csv"
            with source.open("rb") as stream:
                hashes.append((source.name, hashlib.file_digest(stream,"sha256").hexdigest()))
            conn.read_csv(str(source), all_varchar=True).create_view("source_csv", replace=True)
            conn.execute(f"""CREATE OR REPLACE TABLE {table} AS
                         SELECT nullif(trim(COLUMNS(*)), '') FROM source_csv""")
        conn.execute("DROP TABLE IF EXISTS order_facts")
        conn.execute((ROOT / "sql/orders.sql").read_text(encoding="utf-8"))
        counts = conn.execute("""SELECT count(*), count(DISTINCT order_id),
                                 (SELECT count(*) FROM orders) FROM order_facts""").fetchone()
        if len(set(counts)) != 1:
            raise ValueError(f"Order grain check failed: {counts}")
        snapshot = hashlib.sha256("".join(value for _,value in sorted(hashes)).encode()).hexdigest()
        mode = {OLIST_ID:"Historical Olist (M8 verified)", FIXTURE_ID:"Synthetic demo"}.get(snapshot,"Custom snapshot (source unverified)")
        conn.execute("CREATE OR REPLACE TABLE snapshot_origin AS SELECT ? AS snapshot_id, ? AS mode", [snapshot,mode])
        conn.execute("COMMIT")
        return conn.execute(SUMMARY).fetchall()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("database", type=Path)
    args = parser.parse_args()
    print("outcome, orders, reviewed orders, mean order score, low-score %")
    for result in build(args.directory, args.database):
        print(*result, sep=", ")
