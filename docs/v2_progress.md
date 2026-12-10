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

## M9 — 2026-12-09 — delivered locally; H1 open

The owner authorized M9 with the latest valid review as the primary definition. The historical mean remains available for comparison. Business pages use the order-grain [cohort SQL](../sql/m9_cohort.sql) and shared [metric implementation](../workflow/business.py). The [metric dictionary](../configs/metrics.json) now uses low_review_v2. No new order warehouse rebuild is required for the audited V1 database.

- **Executive Overview** shows current/reference denominators, order and rate changes, coverage, monthly trends, masked segment drill-down, local investigation queue and a separate synthetic V1 release-status panel.
- **Business Analytics** covers trends, fulfilment percentiles, review severity and Wilson intervals, segment burden, Pareto, midpoint change decomposition and the investigation editor. Primary seller assignment uses largest merchandise subtotal and seller ID for ties. Product-category analysis is deferred pending dimension import. The quality/QA queue counts remain unavailable until their respective later milestones.
- **Persistence** uses version-checked SQLite updates, immutable pinned aggregate evidence, UTC revision history and explicit submits. The snapshot namespace separates historical records from fixtures. The ZIP export contains the analyst's text, a linked chart and hashed aggregate evidence. No analyst answers were seeded.
- **Source checks** on the read-only M8 warehouse reproduced 99,441 unique order references, 96,470 delivery-eligible orders, 6,534 late orders, and 98,673 reviewed orders. V2 flagged 14,494 low reviews and V1 flagged 14,449. The July/August 2018 check used 6,292 and 6,512 orders respectively. Both outcomes reconciled for state, month and primary seller to within 0.0000000001 percentage points. These are software verification results.
- **Validation**: python -m pytest -q from the project virtual environment. Tests cover the five-tab workspace, reference eligibility, missing timestamps and empty cohorts, review tie-breaks, synthetic snapshot identity, Wilson intervals, entry/exit terms, filter apply/reset, explicit draft submission, reopening in a fresh app session, conflicting updates, lifecycle and export. The local dashboard health endpoint returned ok on port 8517.

Final local regression: **40 tests and 21 subtests passed**, with the pre-existing Starlette test-client deprecation warning. Ruff checks passed for the new Python modules and test file.

At the end of M9, H1 was open and M10 was pending.

## M10–M13 engineering delivery

The quality workbench, annotation studio, model comparison, QA and action tracking are implemented. Three H1 drafts are saved locally. Human adjudication, benchmark approval, blind output review, manual QA and release signoff remain open. See the [operating guide](v2_operations.md) for historical counts, fixture scope and reproduction, and the [test receipt](qa/latest.json) for automated checks.
