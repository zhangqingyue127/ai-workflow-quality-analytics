"""QA state transitions and transparent workload assumptions."""

LIFECYCLE = {
    "open": ["triaged"],
    "triaged": ["in progress"],
    "in progress": ["fixed"],
    "fixed": ["verified", "reopened"],
    "verified": ["closed", "reopened"],
    "closed": ["reopened"],
    "reopened": ["triaged", "in progress"],
}


def advance(store, record, state, values, actor):
    old = record["data"]
    if state not in LIFECYCLE[old["state"]]:
        raise ValueError("Invalid defect transition.")
    if state == "fixed" and not all(
        values.get(k, "").strip() for k in ("cause", "fix", "test")
    ):
        raise ValueError("A cause, fix and regression test are required.")
    if state in ("verified", "closed") and (
        values.get("test_result") != "passed"
        or not values.get("verification", "").strip()
    ):
        raise ValueError("Verification needs a passing test and linked evidence.")
    if state in ("verified", "closed") and (
        not values.get("verification_run") or old.get("test") != values.get("test")
    ):
        raise ValueError("Verify the regression test linked to the fix.")
    if state == "reopened" and not values.get("verification", "").strip():
        raise ValueError("Explain the failed verification.")
    store.append(
        "defect",
        record["id"],
        dict(old, **values, state=state),
        actor,
        record["revision"],
    )


def workload(volume, coverage, error, manual, review, oversight, rework):
    if (
        not 0 <= coverage <= 1
        or not 0 <= error <= 1
        or min(volume, manual, review, oversight, rework) < 0
    ):
        raise ValueError("Invalid scenario assumptions.")
    base = volume * manual
    assisted = volume * (
        (1 - coverage) * review + coverage * (oversight + error * rework)
    )
    threshold = (
        (manual - (1 - coverage) * review - coverage * oversight) / (coverage * rework)
        if coverage * rework
        else None
    )
    return dict(
        baseline_hours=base / 60,
        assisted_hours=assisted / 60,
        saved_hours=(base - assisted) / 60,
        break_even_error=threshold,
    )
