import json
from pathlib import Path

import duckdb
import pytest
from fastapi.testclient import TestClient

from workflow.__main__ import FIXTURES
from workflow.analytics import build
from workflow.api import create_app
from workflow.evaluate import CASES, evaluate, summarize
from workflow.service import INTENTS, baseline, decide


def test_order_grain_and_repeat_build(tmp_path):
    database = tmp_path / "olist.duckdb"
    assert build(FIXTURES, database) == build(FIXTURES, database)
    with duckdb.connect(str(database), read_only=True) as conn:
        rows = conn.execute("SELECT order_id,item_count,paid,score,late FROM order_facts ORDER BY order_id").fetchall()
    assert rows == [("O01", 2, 52, 5, False), ("O02", 1, 42, None, None)]


def test_split_and_reference_labels():
    cases = [json.loads(s) for s in CASES.read_text().splitlines()]
    assert len(cases) == len({c["case_id"] for c in cases}) == len({c["text"].casefold() for c in cases}) == 150
    for split, n in [("dev",105), ("test",45)]:
        partition = [c for c in cases if c["split"] == split]
        assert len(partition) == n
        assert {c["intent"] for c in partition} == set(INTENTS)
    gold = {c["text"]: c["intent"] for c in cases}
    rows = evaluate(cases, gold.get)
    assert summarize(rows)["macro_f1"] == 1
    assert all(r["action_ok"] and r["facts_ok"] for r in rows)


@pytest.mark.parametrize(("message", "expected"), [
    ("Tracking link?", "tracking"), ("late delivery", "late"), ("cancel", "cancel"),
    ("send it back", "refund"), ("glass cracked", "damage"), ("missing item", "wrong"),
    ("invoice please", "billing"), ("hello", "unknown"),
])
def test_intents(message, expected):
    assert baseline(message) == expected


@pytest.mark.parametrize("message", ["", "  ", "a"*2001, None])
def test_invalid_text(message):
    with pytest.raises(ValueError):
        decide(message, "ID", "processing")


@pytest.mark.parametrize("identifier", ["", "a/b", "x"*81, " "])
def test_invalid_id(identifier):
    with pytest.raises(ValueError):
        decide("help", identifier, "processing")


@pytest.mark.parametrize("state,action", [("processing","request_cancel"),("shipped","review_cancel"),
                                          ("delivered","review_cancel"),("canceled","review_cancel")])
def test_cancellation(state, action):
    assert decide("please cancel", "A", state)["action"] == action


def test_unknown_state():
    with pytest.raises(ValueError):
        decide("help", "A", "bogus")


def test_unrecognized_model_output_routed_for_review():
    assert decide("ticket", "A", "processing", lambda _: "other")["action"] == "manual_review"


def test_review_lifecycle(tmp_path):
    with TestClient(create_app(tmp_path / "queue.db")) as api:
        ticket = dict(ticket_id="1", order_id="A", text="refund", status="delivered")
        first = api.post("/tickets", json=ticket)
        assert first.json()["state"] == "pending"
        assert api.post("/tickets", json=ticket).json() == first.json()
        assert api.post("/tickets", json=dict(ticket,text="cancel")).status_code == 409
        assert len(api.get("/reviews").json()) == 1
        for _ in range(2):
            assert api.post("/reviews/1", json={"outcome":"approved"}).status_code == 200
        assert api.post("/reviews/1", json={"outcome":"rejected"}).status_code == 409
        assert api.get("/reviews").json() == []
        assert api.post("/reviews/absent", json={"outcome":"approved"}).status_code == 404
        assert api.post("/tickets", json=dict(ticket,status="nope")).status_code == 422
        api.post("/tickets", json=dict(ticket,ticket_id="2",text="tracking link"))
        assert api.post("/reviews/2", json={"outcome":"approved"}).status_code == 409
