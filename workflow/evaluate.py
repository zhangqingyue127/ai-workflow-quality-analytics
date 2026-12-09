"""Evaluate a fixed split. Model imports are optional for the rule baseline."""
import argparse
import json
import time
from collections import Counter
from pathlib import Path
from statistics import mean, median

from workflow.service import INTENTS, baseline, decide

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "data/evaluation/cases.jsonl"
OPTIONS = "tracking, late, cancel, refund, damage, wrong, billing"
EXAMPLES = ("Where is my parcel? => tracking; My delivery is overdue. => late; "
            "Please cancel my order. => cancel; I want to return this item. => refund; "
            "My item arrived broken. => damage; You sent the wrong item. => wrong; "
            "I was charged twice. => billing.")


def flan(model_dir, enhanced):
    import torch
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
    torch.set_num_threads(4)
    tokenizer = AutoTokenizer.from_pretrained(model_dir, local_files_only=True)
    model = AutoModelForSeq2SeqLM.from_pretrained(model_dir, local_files_only=True).eval()

    def classify(text):
        prefix = f"Classify this support message. Choose one label: {OPTIONS}.\n"
        if enhanced:
            prefix += "Examples: " + EXAMPLES + "\n"
        encoded = tokenizer(prefix + "Message: " + text + "\nLabel:", return_tensors="pt")
        with torch.inference_mode():
            output = model.generate(**encoded, max_new_tokens=8, do_sample=False)
        return tokenizer.decode(output[0], skip_special_tokens=True).strip().lower().strip(".")
    return classify


def summarize(rows):
    scores = []
    for label in INTENTS:
        tp = sum(r["expected"] == r["intent"] == label for r in rows)
        denominator = sum((r["expected"] == label) + (r["intent"] == label) for r in rows)
        scores.append(2 * tp / denominator if denominator else 0)
    return dict(cases=len(rows), accuracy=mean(r["expected"] == r["intent"] for r in rows),
                macro_f1=mean(scores), reference_action_match=mean(r["action_ok"] for r in rows),
                context_match=mean(r["facts_ok"] for r in rows),
                review_rate=mean(r["needs_review"] for r in rows),
                median_ms=median(r["latency_ms"] for r in rows),
                errors=dict(Counter(r["expected"] + " -> " + r["intent"] for r in rows
                                    if r["expected"] != r["intent"])))


def evaluate(cases, classify):
    results = []
    for c in cases:
        start = time.perf_counter()
        result = decide(c["text"], c["order_id"], c["status"], classify)
        elapsed = (time.perf_counter() - start) * 1000
        results.append(dict(case_id=c["case_id"], expected=c["intent"], expected_action=c["action"],
                            action_ok=result["action"] == c["action"],
                            facts_ok=all(result[k] == c[k] for k in ("order_id", "status")),
                            latency_ms=elapsed, **result))
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["rules", "basic", "enhanced"])
    parser.add_argument("--split", choices=["dev", "test"], default="test")
    parser.add_argument("--model", type=Path, default=ROOT / "artifacts/flan-t5-small")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    all_cases = [json.loads(s) for s in CASES.read_text(encoding="utf-8").splitlines()]
    cases = [c for c in all_cases if c["split"] == args.split]
    classifier = baseline if args.mode == "rules" else flan(args.model, args.mode == "enhanced")
    rows = evaluate(cases, classifier)
    report = dict(mode=args.mode, split=args.split, summary=summarize(rows), rows=rows)
    args.output.parent.mkdir(exist_ok=True, parents=True)
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report["summary"]))
