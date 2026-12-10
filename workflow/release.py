"""Explicit local model execution on frozen reviewed cases, never on page load."""

import argparse
from pathlib import Path
from workflow.benchmark import run_variant
from workflow.evaluate import ROOT, flan
from workflow.ledger import Ledger, fingerprint
from workflow.service import baseline


def execute(store, version, split, variant, actor, model=None):
    manifests = {v["id"]: v["data"] for v in store.entries("freeze")}
    if version not in manifests:
        raise ValueError("Unknown frozen manifest.")
    manifest = manifests[version]
    if not any(c["split"] == split for c in manifest["cases"]):
        raise ValueError("No approved cases assigned to this split.")
    source = (
        Path(__file__).read_bytes()
        + Path(__file__).with_name("benchmark.py").read_bytes()
        + Path(__file__).with_name("service.py").read_bytes()
        + Path(__file__).with_name("evaluate.py").read_bytes()
    )
    import hashlib

    code = hashlib.sha256(source).hexdigest()
    model_hash = None
    if variant != "rules":
        model = Path(model or ROOT / "artifacts/flan-t5-small")
        with (model / "model.safetensors").open("rb") as stream:
            digest = hashlib.sha256()
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
            model_hash = digest.hexdigest()
        classify = flan(model, variant == "candidate")
    else:
        classify = baseline
    run_id = fingerprint([version, split, variant, code, model_hash])
    previous = {r["id"]: r for r in store.entries("run")}
    if run_id in previous:
        return run_id
    if split == "locked" and any(
        r["data"]["manifest"] == version
        and r["data"]["split"] == split
        and r["data"]["variant"] == variant
        for r in previous.values()
    ):
        raise ValueError(
            "Locked variant already evaluated; use regression data for tuning."
        )
    if split == "locked":
        import uuid

        store.append(
            "locked_attempt",
            version + "/" + variant,
            dict(run_id=run_id, attempt=uuid.uuid4().hex),
            actor,
        )
    result = run_variant(manifest, split, variant, classify)
    result.update(
        manifest=version,
        policy=manifest["policy"],
        code=code,
        model_hash=model_hash,
        mode="local",
        run_id=run_id,
    )
    store.append("run", run_id, result, actor)
    return run_id


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest")
    p.add_argument("split", choices=["dev", "locked", "regression"])
    p.add_argument("variant", choices=["rules", "basic", "candidate"])
    p.add_argument("--actor", required=True)
    p.add_argument("--model", type=Path)
    args = p.parse_args()
    print(
        execute(
            Ledger(ROOT / "artifacts/operations.sqlite", "synthetic-benchmark"),
            args.manifest,
            args.split,
            args.variant,
            args.actor,
            args.model,
        )
    )
