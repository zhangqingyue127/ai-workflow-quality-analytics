# Milestone log

## M0 — 2026-12-09

Initialized a local Git repository and Python 3.14.6 virtual environment in the selected workspace. Added dependency and interpreter configuration, an inventory command, five synthetic CSV fixtures, milestone and defect templates, and automated bootstrap tests.

### Acceptance evidence

| Check | Observed result |
| --- | --- |
| Install requirements in the virtual environment with pip and `--no-index` | Exit 0 |
| `python -m workflow` | 2 customers, 2 orders, 3 items, 3 payments, 1 review (synthetic) |
| `python -m unittest discover -s tests -v` | All 3 tests passed |
| Olist ZIP integrity | 44,717,580 bytes, all ZIP entries passed CRC verification |

Downloaded [Olist's Kaggle archive](https://www.kaggle.com/api/v1/datasets/download/olistbr/brazilian-ecommerce) to `data/raw/olist.zip`. Local SHA-256: `967e41e04fc306fe604e2a693f488995a8b41e5047418f8a5c8e4abd6deca784`. Extracted the five project tables and counted logical CSV records, excluding headers.

| Raw table | Records |
| --- | ---: |
| Customers | 99,441 |
| Orders | 99,441 |
| Items | 112,650 |
| Payments | 103,886 |
| Reviews | 99,224 |

### Remaining scope

The share page reported a download failure for its English specification. Acceptance here covers the visible M0 instructions. Compare any additional requirements when the original file becomes available. For reproduction, use the commands in [the project README](../README.md).

## M1–M7 — 2026-12-09

| Stage | Implemented | Verification and open items |
| --- | --- | --- |
| M1 | Eighteen audit rules, conditional denominators, example IDs and one independent defect injection per rule | All target rules detected their injected defect. Clean fixture had zero flags. Raw exceptions in [quality.md](quality.md). Original rule-by-rule specification unavailable. |
| M2 | DuckDB fact table with independent item, payment and review aggregates; monthly/state views and delivery comparison | 99,441 distinct orders preserved. Repeat build and one-to-many fixture covered by regression. [Business results](business-analysis.md). |
| M3 | Seven intents, 105 development and 45 test messages with reference actions, plus an annotation protocol | Split size, unique text, intent coverage and policy compatibility validated. Independent human labeling pending. |
| M4 | Rule classifier, real FLAN-T5 inference, prompt variants, structured response, fallback and review policy | Tested invalid input, unsupported labels, state-dependent cancellation and operational guidance. |
| M5 | Same-split comparison, per-case latency, action match, context copying and error analysis | All three methods ran across 45 held-out messages each. [Results and limitations](model-evaluation.md). |
| M6 | Six Streamlit sections, interactive state filters, per-case error drill-down and configurable review-cost simulation | Six application-level page tests and the project pytest suite ran locally. Initial pandas 3.1.2 native import failed on this Windows machine; pinned working version 2.3.3. |
| M7 | Local FastAPI service, idempotent SQLite review queue, CI workflow and Dockerfile | Local API lifecycle tested including invalid and repeated transitions. No Docker engine on Windows/WSL and no hosted CI run or public deployment. |

Full test command, model acquisition, service startup and reproduction details are in the [runbook](runbook.md). Raw orders, model weights and the generated database are excluded from Git.

Final local suite: 36 tests passed, plus 21 unittest subtests; one Starlette test-client deprecation warning. Pip reported no broken requirements. A host-side HTTP probe received `ok` from the Streamlit health endpoint on port 8517 and HTTP 200 from the API documentation on port 8017.
