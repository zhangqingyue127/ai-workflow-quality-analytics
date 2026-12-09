# M8 baseline audit — 2026-12-09

V1 reference: commit `6a215cd04851aae4726b4410cab46fec1f3477d9`, clean main at audit start. Scope: local Windows application, saved test runs and historical Olist snapshot. V2 requirements are in [the addendum](../V2_UPGRADE_SPEC.md). Human acceptance is pending.

## Warehouse and reconciliation

The archive SHA-256 matches the M0 record (`967e41e04fc306fe604e2a693f488995a8b41e5047418f8a5c8e4abd6deca784`). All five extracted CSV row counts matched their DuckDB tables: customers 99,441; orders 99,441; items 112,650; payments 103,886; reviews 99,224. The archive also contains product, translation, seller and geolocation tables. They are outside the current warehouse and require key and coverage checks before use.

DuckDB contains those five source tables, the order_facts table and a source_csv loader view. Persisted facts have order ID, status, customer state, purchase/actual/promised dates, late flag, item count, merchandise, freight, paid and mean score. The order grain is enforced by the build assertion; it is not a declared database constraint. The source tables retain detail such as item seller and review timestamps. The customer state is a destination attribute.

| Reconciliation | Independent result |
| --- | --- |
| Order rows / unique order IDs | 99,441 / 99,441 |
| Sum of fact item counts / raw items | 112,650 / 112,650 |
| Paid, raw and derived | BRL 16,008,872.12 in each; 99,440 orders have a payment |
| Merchandise, raw and derived | BRL 13,591,643.70 in each |
| Freight, raw and derived | BRL 2,251,909.54 in each |
| Purchase date extent | 2016-09-04 through 2018-10-17; boundary months are partial |
| Delivered with usable dates / late | 96,470 / 6,534 |

The three independent child aggregates in sql/orders.sql avoid multiplying items by payment rows. The monetary reconciliation verifies the source-to-fact transformation. A different question is whether each customer's recorded payment equals items plus freight. On that check, 303 of 98,665 comparable orders exceeded BRL 0.01. The rerun of all 18 rules reproduced the saved report, including eight Q12 delivery-timestamp flags. V1 retains at most three example keys per rule and lacks a full reviewable issue inventory.

### Review-definition sensitivity

V1 averages all ratings per order and flags a mean at or below 2. The proposed retrospective alternative selects the most recently answered valid review, then latest creation time and ascending review ID to break ties. The candidate uses only valid scores from 1–5. Among 98,673 reviewed orders, 547 have multiple valid reviews. The low-score count changes from 14,449 (14.6433%) to 14,494 (14.6889%). Seven orders leave the group and 52 enter, a net increase of 45 or 0.0456 percentage points. Both measures use the same snapshot. The full-population figure includes orders outside the delivered-only dashboard comparison. Keep separate versioned metric IDs. For historical as-of reporting, the availability date of each review must also be considered.

[Read-only reconciliation SQL](../sql/m8_baseline.sql) · [Metric dictionary](../configs/metrics.json)

## Pages, filters and migration

| V1 page | Current input, filter and calculation | Incremental destination |
| --- | --- | --- |
| Order overview | DuckDB order_facts, state only, purchase month, count and sum(paid). Monthly SQL lives in dashboard.py. | M9 executive and trends views with shared period, reference cohort, payment coverage and units. |
| Delivery and reviews | Same facts/state, non-null late, count orders and reviews, mean order score, low-score share among reviewed. SQL also appears in analytics.SUMMARY. | M9 shared SQL for eligibility, delay bins, percentiles, Wilson intervals and state-month comparison. |
| Data quality | docs/quality.md, full snapshot; per-rule denominators. No interactive adjudication. | M10 versioned issue queue; mask record examples, link classification and before/after evidence. |
| Model evaluation | docs/evaluation/*.json, one comparison table over all saved modes. Accuracy, macro-F1, action/context match, predicted review share, median latency. | M12 run IDs, frozen manifests, failure counts and gated comparisons. Keep benchmark filters independent. |
| Error analysis | Selected mode; intent mismatches joined to synthetic text by case ID. | M11/M12 separate annotation and blinded prediction review; expose reasons and correction history. |
| Review simulation | Selected mode, volume and minutes per review. Uses predicted review share and flags errors among automatic tickets. | M13 explicitly modeled oversight and rework costs; keep assumed time separate from observations. |

V1 uses a radio selector and re-queries on widget updates; only the first two pages use the state filter. No shared date selector, saved investigation or comparison history was found. No repository screenshot was available. The six Streamlit AppTests exercised navigation; these are automated, not manual QA evidence.

## Evaluation, human work and deployment

The five tiny synthetic CSV fixtures exercise joins. Separately, the ticket JSONL contains 105 development and 45 test requests across seven intents. Each of the three saved runs contains the same test case IDs. Rules/basic/enhanced have 17/16/10 correct intents and macro-F1 0.456/0.288/0.170. Their automatic subsets have 5/8, 4/8 and 0/0 incorrect reference actions respectively; the last error rate is unavailable. Predictions and timing are saved. A malformed generated label is collapsed to unknown; raw generation, retry/failure receipts, policy version and benchmark freeze are missing. Model comparisons in this audit use stored results. The rules replay matched every per-case field except measured latency.

The V1 local ticket API supports submission, listing pending reviews, and approving/rejecting a ticket. SQLite's tickets table stores current state. No local artifacts/reviews.sqlite existed at inspection. Human annotation counts, independent ratings, investigations, reviewer time and release decisions are unavailable. The API regression uses a temporary database. Introduce versioned SQLite workbench tables alongside this API with immutable revisions and explicit human submit; keep fixture and demo records separate.

Dependency inventory: pyproject.toml declares Python >=3.11. requirements.txt pins seven direct application/test packages. requirements-model.txt specifies the optional Torch/Transformers environment. No transitive lockfile was found. Dockerfile and CI configuration exist; this audit validates local execution only.

## M9 review decision

Start with a single shared order-cohort query feeding the two business pages. Preserve the V1 mean-score series and expose the latest-review definition as a separately named series if approved. Use state and purchase month as the initial exhaustive dimensions. Add current/reference counts, coverage and partial-period warnings before Pareto and mix/within-state decomposition. Store the investigation scope and SQL reference before asking the analyst for observations. Product and seller segmentation can follow a separate grain audit. No historical result should be relabeled using a new definition.
