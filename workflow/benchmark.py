"""Human-only benchmark revisions, blind sampling and immutable evaluation releases."""

import json
import random
from collections import defaultdict

from workflow.evaluate import CASES
from workflow.ledger import fingerprint
from workflow.service import GUIDANCE, INTENTS

POLICY = "after-sales-v2.1"


def cases():
    return {
        row["case_id"]: row
        for row in (
            json.loads(line) for line in CASES.read_text(encoding="utf-8").splitlines()
        )
    }


def sample(population, seed):
    groups = defaultdict(list)
    for c in population.values():
        groups[(c["intent"], c["status"], c["action"] != "show_status")].append(
            c["case_id"]
        )
    rng = random.Random(seed)
    buckets = list(groups.values())
    rng.shuffle(buckets)
    for b in buckets:
        rng.shuffle(b)
    sequence = []
    while any(buckets):
        sequence.extend(b.pop() for b in buckets if b)
    return sequence


def annotate(store, case, values, actor, revision):
    data = dict(values, case_id=case["case_id"], policy=POLICY, origin="human")
    if (
        data["state"] in ("submitted", "ambiguous", "skipped")
        and not data["reason"].strip()
    ):
        raise ValueError("A reason is required.")
    if data["state"] == "submitted":
        if (
            data["intent"] not in INTENTS
            or data["action"] not in GUIDANCE
            or not data["evidence"].strip()
            or not data.get("required_facts")
            or not data["family"].strip()
            or not isinstance(data["review"], bool)
        ):
            raise ValueError(
                "Complete the label, action, review flag, family and evidence."
            )
    if data["pass"] == 2:
        first = {r["id"]: r["data"] for r in store.entries("annotation")}
        if first.get(case["case_id"] + "/1", {}).get("state") != "submitted":
            raise ValueError("Submit the first pass before a blind second pass.")
        data["first_revision"] = next(
            r["revision"]
            for r in store.entries("annotation")
            if r["id"] == case["case_id"] + "/1"
        )
    return store.append(
        "annotation", case["case_id"] + "/" + str(data["pass"]), data, actor, revision
    )


def freeze(store, population, actor, gates):
    records = store.entries("annotation")
    labels = {}
    revisions = {r["id"]: r["revision"] for r in records}
    for rec in sorted(records, key=lambda r: r["data"]["pass"]):
        v = rec["data"]
        if v["pass"] == 2 and v.get("first_revision") != revisions.get(
            v["case_id"] + "/1"
        ):
            continue
        if v["state"] == "submitted":
            labels[v["case_id"]] = dict(v, revision=rec["revision"])
        else:
            labels.pop(v["case_id"], None)
    if not labels:
        raise ValueError("No submitted human-reviewed cases.")
    # Connected components enforce both order and template-family isolation.
    parents = {}

    def root(k):
        parents.setdefault(k, k)
        while k != parents[k]:
            parents[k] = parents[parents[k]]
            k = parents[k]
        return k

    for key, v in sorted(labels.items()):
        order = "order:" + population[key]["order_id"]
        family = "family:" + v["family"].strip().casefold()
        parents[root(order)] = root(family)
    clusters = defaultdict(list)
    for key in sorted(labels):
        clusters[root("order:" + population[key]["order_id"])].append(key)
    items = []
    for group, ids in sorted(clusters.items()):
        # Previously exposed V1 test cases are regression-only, including linked families.
        split = (
            "regression"
            if any(population[i]["split"] == "test" for i in ids)
            else ("locked" if int(fingerprint(group)[:8], 16) % 4 == 0 else "dev")
        )
        for key in ids:
            c = population[key]
            items.append(
                {
                    **{f: c[f] for f in ("case_id", "order_id", "text", "status")},
                    "gold": labels[key],
                    "split": split,
                }
            )
    manifest = dict(
        policy=POLICY, cases=items, gates=gates, population=fingerprint(population)
    )
    version = fingerprint(manifest)
    store.append("freeze", version, manifest, actor)
    return version


def assess(rows):
    n = len(rows)
    auto = [r for r in rows if r.get("guarded") and not r["guarded"]["needs_review"]]
    need = [r for r in rows if r["gold_review"]]

    def ratio(k, total):
        return k / total if total else None

    latency = sorted(r["ms"] for r in rows)
    from math import ceil

    return dict(
        scheduled=n,
        failures=sum(bool(r["failure"]) for r in rows),
        joint=ratio(sum(r["joint"] for r in rows), n),
        raw_valid=ratio(sum(r["raw_valid"] for r in rows), n),
        auto_coverage=ratio(len(auto), n),
        auto_n=len(auto),
        auto_error=ratio(sum(not r["joint"] for r in auto), len(auto)),
        review_n=len(need),
        review_recall=ratio(
            sum(bool(r.get("guarded") and r["guarded"]["needs_review"]) for r in need),
            len(need),
        ),
        p50_ms=latency[ceil(n * 0.5) - 1] if n else None,
        p95_ms=latency[ceil(n * 0.95) - 1] if n else None,
        cost=None,
    )


def run_variant(manifest, split, variant, classify):
    from time import perf_counter
    from workflow.service import decide

    rows = []
    for c in manifest["cases"]:
        if c["split"] != split:
            continue
        gold = c["gold"]
        start = perf_counter()
        result = None
        raw = None
        failure = None
        try:
            raw = classify(c["text"])
            result = decide(c["text"], c["order_id"], c["status"], lambda _: raw)
            # Guarded candidate escalates tracking inquiries after the shipment has arrived.
            if (
                variant == "candidate"
                and result["intent"] == "tracking"
                and c["status"] in ("delivered", "canceled")
            ):
                result.update(
                    action="manual_review",
                    guidance=GUIDANCE["manual_review"],
                    needs_review=True,
                )
        except Exception as exc:
            failure = type(exc).__name__
        valid = raw in INTENTS
        error = "ok"
        if failure:
            error = "execution"
        elif not valid:
            error = "invalid_label"
        elif result["intent"] != gold["intent"]:
            error = "intent"
        elif result["action"] != gold["action"]:
            error = "action"
        elif result["needs_review"] != gold["review"]:
            error = "routing"
        elif any(
            result.get(field) != c.get(field) or field not in result
            for field in gold["required_facts"]
        ):
            error = "context"
        rows.append(
            dict(
                case_id=c["case_id"],
                expected=gold["intent"],
                expected_action=gold["action"],
                gold_review=gold["review"],
                raw=raw,
                raw_valid=valid,
                guarded=result,
                context_evidence=["order_id", "status"] if result else [],
                joint=error == "ok",
                error=error,
                failure=failure,
                ms=(perf_counter() - start) * 1000,
            )
        )
    if not rows:
        raise ValueError("No eligible cases in this split.")
    return dict(variant=variant, split=split, rows=rows, metrics=assess(rows))


def gate(run, gates, critical_open):
    m = run["metrics"]
    if (
        critical_open
        or m["failures"]
        or (m["auto_error"] is not None and m["auto_error"] > gates["max_auto_error"])
    ):
        return "blocked"
    if (
        min(m["auto_n"], m["review_n"]) < gates["min_support"]
        or m["review_recall"] is None
    ):
        return "insufficient evidence"
    if m["review_recall"] < gates["min_recall"] or m["joint"] < gates["min_joint"]:
        return "blocked"
    return "eligible for human review"
