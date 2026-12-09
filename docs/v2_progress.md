# V2 progress

## M8 — 2026-12-09 — audit complete, awaiting owner review

Baseline evidence: [audit](v2_baseline_audit.md), [SQL](../sql/m8_baseline.sql), [metric dictionary](../configs/metrics.json). The original [V2 specification](../V2_UPGRADE_SPEC.md) was copied alongside the README and its SHA-256 matched the supplied file. The README links to this audit. Application logic and saved V1 results remain at the baseline revision.

| Local command or inspection | Result |
| --- | --- |
| Python version; pip check | 3.14.6; no broken requirements |
| python -m pytest -q | 36 passed, 21 subtests passed, one pre-existing Starlette TestClient deprecation warning |
| python -m unittest discover -s tests -v | 5 unittest cases passed (overlap with pytest) |
| python -m workflow | Fixture counts 2 customers, 2 orders, 3 items, 3 payments, 1 review |
| python -m workflow.quality data/raw --report TEMP/quality.md | Recomputed report text equals saved report |
| python -m workflow.analytics data/raw TEMP/rebuild.duckdb | Rebuilt from source; on-time 89,936, late 6,534; reviewed 89,443 and 6,381 |
| python -m workflow.evaluate rules --output TEMP/rules.json | 45 cases; per-case replay matches after excluding latency |
| sql/m8_baseline.sql against artifacts/olist.duckdb read-only | Distinct keys, raw amount totals and alternative review definition reconciled as documented |

TEMP denotes a fresh temporary directory for this audit. No model API calls or new human labels were used. Saved model runs were inspected, not timed again. UI screenshots, human review evidence and hosted CI status are outside this local execution evidence.

**Pending owner decision:** review the V1 baseline and decide whether M9 should show the latest valid review as the V2 primary metric alongside the historical V1 order-average metric. M9 implementation and H1 investigations are pending.
