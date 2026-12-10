import hashlib
import json
from datetime import date
from io import BytesIO
from zipfile import ZipFile

import duckdb
import pandas as pd
import pytest

from workflow.__main__ import FIXTURES
from workflow.analytics import ROOT, FIXTURE_ID, build
from workflow.business import monthly, prepare, scope, segments, summary, wilson
from workflow.investigations import FIELDS, export, records, save
from streamlit.testing.v1 import AppTest


def test_snapshot_and_backwards_compatible_sql(tmp_path):
    path = tmp_path / "fixture.duckdb"
    build(FIXTURES, path)
    with duckdb.connect(str(path)) as db:
        assert db.execute("SELECT * FROM snapshot_origin").fetchall() == [
            (FIXTURE_ID, "Synthetic demo")
        ]
        db.execute(
            "ALTER TABLE order_reviews ADD COLUMN review_answer_timestamp TIMESTAMP"
        )
        db.execute("UPDATE order_reviews SET review_answer_timestamp='2018-01-10'")
        db.execute(
            "INSERT INTO order_reviews(review_id,order_id,review_score,review_answer_timestamp) VALUES ('R02','O01','2','2018-01-11'),('R03','O01','1','2018-01-11')"
        )
        frame = prepare(db.execute((ROOT / "sql/m9_cohort.sql").read_text()).df())
    assert len(frame) == frame.order_ref.nunique() == 2
    assert frame.rating.dropna().tolist() == [2]
    assert frame.processing_days.isna().all()
    first = scope(frame, date(2018, 1, 1), date(2018, 1, 1), "SP")
    assert summary(first)["paid_brl"] == 52
    assert summary(first)["low_count"] == 1
    assert first.legacy_rating.item() == 5
    empty = scope(frame, date(2017, 1, 1), date(2017, 1, 1), "SP")
    assert monthly(empty, "2017-01-01", "2017-02-28")["Late delivery %"].isna().all()
    assert monthly(empty, "2017-01-01", "2017-02-28").orders.tolist() == [0, 0]


def test_decomposition_and_pareto():
    def frame(data):
        return pd.DataFrame(data, columns=["state", "late_count", "delivery_n"])

    cur = frame([("A", 5, 10), ("C", 1, 10), ("Z", 0, 0)])
    ref = frame([("A", 1, 5), ("B", 1, 5)])
    out = segments(cur, ref, "state", "Late delivery").set_index("segment")
    assert out.contribution_pp.sum() == pytest.approx(10)
    assert out.loc["C", "entry_exit_pp"] == pytest.approx(5)
    assert out.loc["B", "entry_exit_pp"] == pytest.approx(-10)
    assert out.loc["A", "within_pp"] == pytest.approx(15)
    assert out.loc["A", "cumulative_share_pct"] == pytest.approx(100 * 5 / 6)
    assert out.low_support.all()
    assert (
        segments(cur, ref.iloc[:0], "state", "Late delivery")
        .contribution_pp.isna()
        .all()
    )
    assert pd.isna(wilson(0, 0)[0])
    assert wilson(0, 10) == pytest.approx((0, 27.753), abs=0.001)


def test_investigation_reopen_revision_export(tmp_path):
    path = tmp_path / "workbench.sqlite"
    fields = {k: "fixture text" for k in FIELDS}
    artifact = '{"segments":[{"segment":"A","adverse1":2}]}'
    save(
        path,
        "demo",
        0,
        "Synthetic test",
        "Draft",
        fields,
        {"query_id": "test"},
        artifact,
    )
    with pytest.raises(ValueError):
        save(path, "demo", 0, "Duplicate", "Draft", fields, {}, artifact)
    with pytest.raises(ValueError):
        save(path, "demo", 1, "Skip", "Closed", fields, {}, artifact)
    for v, state in [(1, "Reviewed"), (2, "Action proposed")]:
        save(path, "demo", v, "Synthetic test", state, fields, {}, "{}")
    with pytest.raises(ValueError):
        save(
            path, "demo", 3, "Close", "Closed", dict(fields, evidence_ref=""), {}, "{}"
        )
    save(path, "demo", 3, "Synthetic test", "Closed", fields, {}, "{}")
    (row,) = records(path)
    assert row["version"] == 4 and row["status"] == "Closed"
    assert json.loads(row["scope"]) == {"query_id": "test"}
    assert row["sha256"] == hashlib.sha256(artifact.encode()).hexdigest()
    with ZipFile(BytesIO(export(row))) as bundle:
        assert bundle.read("evidence.json").decode() == artifact
        assert set(bundle.namelist()) == {
            "evidence.json",
            "investigation.md",
            "chart.svg",
        }


def test_apply_reset_and_explicit_save_on_fixture(tmp_path):
    database = tmp_path / "fixture.duckdb"
    build(FIXTURES, database)
    script = f"from pathlib import Path\nimport streamlit as st\nst.session_state.english=True\nfrom workflow.business_ui import render\nrender('Business Analytics',Path({str(database)!r}))"
    app = AppTest.from_string(script, default_timeout=30).run()

    def button(label):
        return next(w for w in app.button if w.label == label)

    assert not app.exception
    assert not list(tmp_path.glob("investigations-*.sqlite"))
    app.sidebar.selectbox[0].select("SP")
    button("Apply").click().run()
    assert app.session_state.active_scope[-1] == "SP"
    button("Reset").click().run()
    assert app.session_state.active_scope[-1] == "All"
    assert app.sidebar.selectbox[0].value == "All"
    app.text_input[0].set_value("Automated fixture only")
    next(w for w in app.text_area if w.label == "Question").set_value(
        "Does this demo save?"
    )
    button("Save investigation").click().run()
    assert not app.exception
    (queue,) = tmp_path.glob("investigations-*.sqlite")
    (row,) = records(queue)
    assert (
        row["status"] == "Draft"
        and json.loads(row["scope"])["mode"] == "Synthetic demo"
    )
    reopened = AppTest.from_string(script, default_timeout=30).run()
    next(w for w in reopened.selectbox if w.label == "Open investigation").select(
        row["id"]
    ).run()
    assert not reopened.exception
    assert reopened.text_input[0].value == "Automated fixture only"
