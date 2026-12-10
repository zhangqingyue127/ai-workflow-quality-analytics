"""Synthetic, isolated workbench acceptance tests. No project-owner decisions are written."""

from concurrent.futures import ThreadPoolExecutor

import pytest
from workflow.benchmark import annotate, freeze, gate, run_variant, sample
from workflow.governance import generate
from workflow.ledger import Ledger
from workflow.operations import advance, workload
from workflow.quality_ui import save_review
from workflow.release import execute
from workflow.release_ui import compare
from workflow.service import baseline

GATES = dict(min_joint=0.8, min_recall=0.95, max_auto_error=0.05, min_support=1)


@pytest.fixture
def store(tmp_path):
    return Ledger(tmp_path / "db.sqlite", "automated-fixture")


def test_ledger_retry_and_isolation(store):
    assert store.entries("annotation") == []
    assert store.append("note", "1", {"x": 1}, "tester") == 1
    assert store.append("note", "1", {"x": 1}, "tester") == 1
    with pytest.raises(ValueError):
        store.append("note", "1", {"x": 2}, "tester")
    with pytest.raises(ValueError):
        store.append("note", "2", {}, "")
    assert Ledger(store.path, "other").entries("note") == []

    def change(n):
        try:
            return store.append("note", "1", {"x": n}, "tester", 1)
        except ValueError:
            return None

    with ThreadPoolExecutor(2) as pool:
        assert sorted([r for r in pool.map(change, [3, 4]) if r]) == [2]
    assert len(store.entries("note", False)) == 2


def test_quality_injected_and_adjudication(store):
    d = generate(None, demo=True)
    assert len(d["matrix"]) == 18
    assert {i["rule"] for i in d["issues"]} == {"Q12", "Q18"}
    assert len({i["order_ref"] for i in d["issues"]}) == 1
    assert d["delivery"] == {"delivered": 1, "eligible": 0, "late": 0}
    issue = next(i for i in d["issues"] if i["rule"] == "Q18")
    assert issue["observed"]["difference"] == "6.00"
    assert issue["ref"] != "O01"
    uid = d["version"] + "/" + issue["id"]
    with pytest.raises(ValueError):
        save_review(
            store,
            uid,
            d["version"],
            issue,
            "confirmed",
            "",
            "quarantine",
            "",
            "tester",
            0,
        )
    save_review(
        store,
        uid,
        d["version"],
        issue,
        "confirmed",
        "fixture mismatch",
        "quarantine",
        "",
        "tester",
        0,
    )
    assert not store.entries("quality_review")[0]["data"]["resolved"]
    save_review(
        store,
        uid,
        d["version"],
        issue,
        "confirmed",
        "fixture mismatch",
        "quarantine",
        "checked fixture",
        "tester",
        1,
    )
    assert store.entries("quality_review")[0]["data"]["resolved"]


def make_cases():
    return {
        str(i): dict(
            case_id=str(i),
            order_id=str(i // 2),
            text="tracking" if i % 2 == 0 else "refund",
            status="delivered",
            intent="tracking" if i % 2 == 0 else "refund",
            action="show_status" if i % 2 == 0 else "review_return",
            split="test" if i == 1 else "dev",
        )
        for i in range(10)
    }


def label(c, p=1):
    return {
        "pass": p,
        "state": "submitted",
        "intent": c["intent"],
        "action": c["action"],
        "review": c["intent"] != "tracking",
        "reason": "synthetic test",
        "family": "family" + str(int(c["case_id"]) // 3),
        "required_facts": ["order_id", "status"],
        "evidence": "fixture",
        "blind": True,
    }


def test_blind_annotation_and_freeze(store):
    pop = make_cases()
    assert sample(pop, 42) == sample(pop, 42)
    assert set(sample(pop, 42)) == set(pop)
    with pytest.raises(ValueError):
        freeze(store, pop, "tester", GATES)
    c = pop["0"]
    with pytest.raises(ValueError):
        annotate(store, c, label(c, 2), "tester", 0)
    with pytest.raises(ValueError):
        annotate(store, c, dict(label(c), required_facts=[]), "tester", 0)
    for c in pop.values():
        annotate(store, c, label(c), "tester", 0)
    version = freeze(store, pop, "tester", GATES)
    manifest = store.entries("freeze")[0]["data"]
    order_splits = {}
    families = {}
    for c in manifest["cases"]:
        assert order_splits.setdefault(c["order_id"], c["split"]) == c["split"]
        assert families.setdefault(c["gold"]["family"], c["split"]) == c["split"]
    assert (
        next(c["split"] for c in manifest["cases"] if c["case_id"] == "0")
        == "regression"
    )
    annotate(store, pop["0"], label(pop["0"], 2), "tester", 0)
    annotate(store, pop["0"], dict(label(pop["0"]), intent="late"), "tester", 1)
    new = freeze(store, pop, "tester", GATES)
    assert new != version
    assert store.entries("freeze")[0]["data"] == manifest
    latest = next(r["data"] for r in store.entries("freeze") if r["id"] == new)
    assert (
        next(c["gold"]["intent"] for c in latest["cases"] if c["case_id"] == "0")
        == "late"
    )


def test_runs_and_paired_gates(store):
    pop = make_cases()
    for c in pop.values():
        annotate(store, c, label(c), "tester", 0)
    version = freeze(store, pop, "tester", GATES)
    manifest = store.entries("freeze")[0]["data"]
    run_id = execute(store, version, "regression", "rules", "tester")
    assert execute(store, version, "regression", "rules", "tester") == run_id
    a = store.entries("run")[0]["data"]
    assert gate(a, GATES, False) == "eligible for human review"
    assert gate(a, GATES, True) == "blocked"
    b = run_variant(manifest, "regression", "candidate", baseline)
    b.update(manifest=version, policy=manifest["policy"], mode="local")
    assert b["metrics"]["auto_error"] is None
    assert gate(b, GATES, False) == "insufficient evidence"
    assert "loss" in {r["outcome"] for r in compare(a, b)}
    with pytest.raises(ValueError):
        compare(a, dict(b, manifest="unrelated"))

    def fail(_):
        raise TimeoutError()

    failed = run_variant(manifest, "regression", "rules", fail)
    assert failed["metrics"]["failures"] == failed["metrics"]["scheduled"]
    assert failed["metrics"]["joint"] == 0
    invalid = run_variant(manifest, "regression", "basic", lambda _: "invalid")
    assert invalid["metrics"]["raw_valid"] == 0


def test_defect_verification(store):
    old = {"id": "D", "data": {"state": "fixed", "test": "test-a"}, "revision": 1}
    store.append("defect", "D", old["data"], "tester")
    evidence = dict(
        test_result="passed",
        verification="fixture log",
        verification_run="abc",
        test="test-a",
    )
    for bad in [dict(test_result="failed"), dict(test="other"), dict(verification="")]:
        with pytest.raises(ValueError):
            advance(store, old, "verified", {**evidence, **bad}, "tester")
    advance(store, old, "verified", evidence, "tester")
    advance(store, store.entries("defect")[0], "closed", evidence, "tester")
    advance(
        store,
        store.entries("defect")[0],
        "reopened",
        dict(verification="observed regression"),
        "tester",
    )
    assert len(store.entries("defect", False)) == 4


def test_workload_edges():
    r = workload(1000, 0.6, 0.05, 5, 4, 1, 10)
    assert r["assisted_hours"] == pytest.approx(2500 / 60)
    assert r["saved_hours"] == pytest.approx(2500 / 60)
    assert workload(0, 0, 0, 5, 4, 1, 0)["break_even_error"] is None
    with pytest.raises(ValueError):
        workload(10, 1.1, 0, 1, 1, 1, 1)
