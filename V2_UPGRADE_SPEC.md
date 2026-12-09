# AI Business Operations Intelligence & Quality Assurance Platform
## V2 incremental upgrade specification for Codex

Status: proposed enhancement, not implemented. This addendum extends the existing `AI Workflow Quality & Analytics` README; it does not replace the functioning V1 pipeline. The existing implementation, outputs and database have not been inspected for this specification. Codex must audit the local repository before editing. Use English UI labels, code and documentation by default. All numeric acceptance targets below are project goals, not observed business or test results.

## 1. Objective and boundaries

Convert a one-click technical demonstration into an analyst workbench that supports repeated business decisions, human review, QA and measured improvements. Keep Olist historical data as the real analytical source; support requests, policies, agent outcomes and review records remain project-created or simulated. Do not claim actual Olist support tickets, refunds, revenue, production adoption, customer ROI or causal impact. Never execute real customer-facing actions. Preserve all V1 features and evidence; reuse the existing technology stack. DuckDB remains the analytical store if already implemented; SQLite is suitable for mutable workbench records. No new LLM framework, microservices, distributed compute or cloud dependency is required.

## 2. M8: audit and establish a baseline before changing code

1. Read README, repository tree, dependency lock/config, existing tests, database schema, Streamlit pages and saved analysis/evaluation artifacts. Run the existing documented tests and smoke commands. Never call paid APIs implicitly.
2. Create `docs/v2_baseline_audit.md` with implemented vs planned features, real vs synthetic sources, actual counts and test results, existing screenshots if available, known issues, and migration plan. Mark absent artifacts as unavailable, not zero.
3. Inventory the current metric definitions, duplicated logic, filters, navigation, annotation and review capabilities. Locate the source of each KPI. Check if payment/item/review joins multiply order rows. Preserve original outputs and Git history; add a migration or additive schema rather than deleting data.
4. Create `docs/v2_progress.md`; at each milestone record files changed, commands, results, limitations and any tasks requiring human input. Stop at the human decision gate when a required human action is pending. Do not impersonate the user or fill final human labels, approvals or analyst conclusions.

Acceptance: existing tests still pass or pre-existing failures are recorded; each page has an identified source and migration plan. Do not claim successful audit without actually executing it.

## 3. Information architecture and dashboard behavior

Replace the flat technical navigation with six decision-oriented workspaces. Existing V1 pages can be consolidated into tabs, not deleted if useful. A compact sidebar shows data snapshot, mode, active analysis filters, saved investigations and review queue counts. Use consistent date/cohort definitions across relevant pages. Provide explicit Apply/Reset controls for expensive queries and a persistent filter summary. Use separate evaluation-run filters; business historical filters must not silently filter unrelated synthetic AI cases. All visuals show denominator, period, units, source and missing-data coverage on hover or via a metric definition panel. No page loads a live model automatically. Empty or unavailable data is explicit. Synthetic/demo mode is visually labelled and never mixed with observed metrics.

### Page 1 — Executive Overview (Operations manager)

Question: What changed, what is most urgent and what should we investigate?

- Header: purchase cohort period, comparison period of equal length (or explicit matched-month strategy), data version and completeness. Avoid comparing partial periods as complete ones.
- Primary KPIs: late delivery rate, low-review rate, and order volume for context. Show actual eligible count and change in percentage points for rates, absolute/relative count change for volume; do not confuse the two. Recorded payment value is context, not net revenue; payment coverage shown.
- Trend chart: separate aligned monthly charts for volume, late delivery and low reviews; show gaps, eligibility and partial cohort warning.
- Top issue table: category/region/seller when available, eligible order count, adverse outcome count, rate, change, contribution to change. Prioritise large burden and actionable differences, not just highest rate.
- Action queue: real analyst-created investigations, pending quality cases, confirmed QA defects, next review date. Clicking an issue opens a scoped investigation or drill-down. No auto-generated approved actions.
- Separate small AI release status card: selected run ID, joint task success, unsafe-auto-handling rate or unavailable, human-review workload. Link to page 5. Do not add business and benchmark counts together.

### Page 2 — Business Analytics & Root Cause (Business analyst)

Question: Where are poor outcomes concentrated, and what plausible explanations merit action?

Tabs: Trends; Fulfilment; Customer experience; Segment comparison; Investigation workbench.

- Trends: order count, status distribution, recorded payments, delay rate and review coverage by month. Purchase month is the default cohort; do not treat it as delivery month. Explicitly mark historical snapshot limitations.
- Fulfilment: delivery duration p50/p90, on-time vs late, delay severity bins (on-time, 1–3, 4–7, 8+ days); actual processing and shipping intervals only where both timestamps exist and are valid. A stage-completion chart is optional; do not pretend independent counts form a sequential funnel. Avoid summing seller orders across sellers because multi-seller orders duplicate.
- Customer experience: rating distribution, low-review rate and review coverage, late vs on-time comparison with Wilson 95% intervals and group sizes. Stratify by state, category, purchase month or delivery distance proxy if valid. Report association, not causality. Do not use review scores as verified complaint labels.
- Segment comparison: region, category, seller where fields exist. State and month are mandatory; optional Olist product/category translation and seller tables may be imported after source/relationship audit. For multi-category orders, use mutually exclusive primary-category assignment with deterministic tie-break and documented rationale, or explicitly item-level analysis. Report denominator and segment coverage. Default suppress rate rankings for n<30; counts may remain visible with caveat. Never hide unfavorable cases.
- Pareto chart: counts of late deliveries or low reviews by segment and cumulative share. Add drill-down into masked order examples and export aggregated table. High rate with small sample is not equivalent to high volume impact.
- Change decomposition: for mutually exclusive segments, show composition vs within-segment rate contributions; implementation specified below. Rank contribution by magnitude and sign. Provide current and reference counts, rates and mix. Do not claim that decomposition identifies causal drivers.
- Investigation workbench: analyst selects a question, period, comparison, dimensions and optional thresholds; save named investigation with query ID, filters, artifact hash and evidence references. User manually writes observation, hypothesis, alternative explanation, recommendation and follow-up metric. Allow draft → reviewed → action proposed → closed (closure requires evidence). Export Markdown with linked charts and reproducible SQL IDs. Provide a template, never pre-fill final conclusions with an LLM.

### Page 3 — Data Quality & Governance (Data quality analyst)

Question: Can the business trust these numbers? What should be fixed first?

- KPI cards: distinct affected orders, critical open issues, metric-eligible coverage, reconciliation status; separate raw vs synthetic defect injection mode.
- Rule matrix by table, severity, frequency, business KPI affected. Trend only if comparable snapshot history actually exists; otherwise show one snapshot and historical data period separately.
- Compare metric values under raw/clean eligibility on the same source snapshot and definition; display excluded count, rate change and reason. Mark naive invalid computations as diagnostic, not canonical KPIs.
- Quality issue queue: filter by rule/severity/status; show masked source record, observed value, rule expectation, downstream KPI, suggested next step. Analyst chooses confirmed defect / expected business exception / false positive / insufficient evidence, plus reason and proposed remediation. Missing delivery date for canceled order may be a valid business exception; do not auto-impute order status or financial amounts.
- Remediation types: adjust rule, quarantine, correct derived transformation, request upstream clarification, accept documented exception. No raw source editing. Persist reviewer decisions and before/after metric reconciliation. Rerun rules and create a new version after accepted changes. Every resolved issue must reference verification evidence.

### Page 4 — Annotation & Human Review Studio (AI product/operations analyst)

Question: Is the input case valid, and is the suggested resolution correct and useful?

Two queues: Benchmark Annotation (gold creation) and Prediction Review (output assessment). Keep them separated.

- Annotation view: masked order facts, as-of timestamp, request, policy version and evidence; editable primary intent, expected action, review flag, reason codes, evidence fields, ambiguity note, scenario tags. Hide AI draft label and prior review by default during blind passes. Save Draft, Skip (reason), Submit Review, Flag Ambiguous. Finalising requires explicit human action and nonempty required fields. Never automatically mark generated labels as human-reviewed.
- Prediction review view: after benchmark freeze, display masked case, expected decision, anonymised model response, raw vs guarded output, validation findings and trace/run version. Reviewer decides accept / correct / escalate; selects primary failure category and can add secondary tags. Rate factuality, relevance, clarity and actionability using 0/1/2 rubric; require evidence/reason for low scores. Blind variant identity where practical; randomise display order deterministically. Include correction and actual active review duration only if directly measured; use start/pause/end with idle exclusion, allow unknown. Never backfill fake times.
- Queue sampling: stratified by intent, risk and scenario, plus random normal cases; store seed and population. Display reviewed/eligible, pending, skipped, corrections and label changes. Sample counts must reflect genuine actions. Freeze only reviewed cases, hash dataset, split by underlying order and template family. Keep dev, locked test and regression sets separate. Corrections to locked cases generate candidate revision, never mutate the existing test version.
- Solo evaluation: label initial sample, then blind second-pass review of at least 20–30 cases later; log disagreements and reasons. Call this self-review consistency, not inter-rater reliability. Optional independent second annotator only when real. UX score is reviewer-based proxy, not customer satisfaction.

### Page 5 — AI Quality & Release Evaluation (AI product/QA)

Question: Should the next model/prompt version be accepted in the prototype, and what must be fixed?

- Comparison table: rule baseline, V1/basic LLM and improved candidate on same frozen benchmark and policy version. Show sample counts, failures/timeouts, raw schema validity, joint success, auto-handling error rate, review recall, coverage, latency and cost if measured. Mock and live results never combined. Distinguish raw vs guarded results.
- Per-intent confusion matrix with invalid/missing bucket; subgroup support and failure rates; failure Pareto by mutually exclusive primary category. Provide linked case drill-down.
- Paired comparison: same-case wins/losses/ties; optional bootstrap by independent group. For release decisions use explicit gate conditions, not average score alone. All thresholds are configurable project criteria agreed before evaluation; e.g. no observed prohibited final action, review recall >=95% if denominator adequate, no critical unresolved regression, and acceptable cost/latency. If safety denominator is zero or test inadequate, gate is inconclusive, never pass by default. A finite benchmark does not establish production readiness.
- Review-routing policy: explore coverage vs observed auto-error and missed review cases across candidate policies on development data; do not treat LLM self-reported confidence as calibrated probability. If no valid score exists, compare discrete rule policies (missing evidence, known status, ambiguity etc.). Freeze candidate policy before held-out evaluation.
- Release checklist: analyst records evidence, decision (approve prototype / conditional / reject / insufficient evidence), open risks and responsible simulated role. No automatic approval, no actual production release.

### Page 6 — QA, Actions & Business Impact (QA / Operations)

Question: Did the proposed fix work? What is the operational trade-off?

Tabs: Defects; Regression tests; Improvement actions; Workload scenario.

- Defect lifecycle: open → triaged → in progress → fixed → verified → closed; reopened if regression fails. Create from a reviewed case or business-quality issue. Required fields: actual vs expected, severity, reproducible steps, source case/run, owner role, suspected/confirmed cause, proposed fix, commit or artifact, regression test ID, verification run. Closure requires a passing linked test and human verification. Do not auto-generate fake issues or closure records.
- Test explorer: show actual executed pytest/test artifacts with counts, environment, commit and pass/fail/skip; distinguish test definition count from executed results. Track baseline vs candidate regressions. Manual test matrix with expected/actual results and evidence; human sign-off required.
- Improvement actions: link to business investigation, data issue or AI defect. Rank by burden, severity, evidence strength, effort (manual estimate) and owner; allow user to override with reason. Use simple priority rubric rather than false-precision scoring. Store target metric, baseline, expected change (hypothesis), validation plan and observed outcome. Never label estimated improvement as measured.
- Workload scenario: editable monthly case volume, manual/review/auto-oversight/rework minutes and optional labour cost; use measured benchmark coverage and auto-error if available, otherwise labelled scenario values. Show workload sensitivity across review policy and time assumptions. No real ROI claim. Human escalation consumes work; rework applies to erroneous auto-handled cases. Display baseline, assisted minutes, difference and break-even. Optional measured self-review durations may inform a scenario but do not generalise to actual staff.

## 4. KPI dictionary and diagnostics

Store canonical definitions in `configs/metrics.yaml` or existing equivalent. Each entry: ID, business question, source SQL, grain, time axis, numerator, denominator, filters, exclusions, units, comparison rule, coverage, caveats, owner role. Use shared metric computation across pages and exports.

| Metric | Calculation | Decision |
|---|---|---|
| Late delivery rate | Late delivered orders / delivered orders with valid actual and promised dates | Fulfilment investigation |
| Low-review rate | Orders with selected review score 1–2 / orders with selected valid review | Experience investigation |
| Order volume | Distinct eligible orders purchased in period | Size/context |
| Late-order burden | Count of late eligible delivered orders | Prioritise operational volume |
| Review coverage | Orders with valid selected review / eligible orders | Guardrail against response bias |
| Recorded payment value | Sum preaggregated valid payments; report payment coverage | Financial context only, not revenue |
| Joint AI success | Correct intent/action/schema/evidence/review decision / all scheduled cases | Candidate quality |
| Auto-handling error | Incorrect or noncompliant auto-handled cases / all auto-handled cases | Safety guardrail |
| Review recall | Correctly routed gold-review cases / all gold-review cases | Escalation safety |
| Auto-handling coverage | Eligible simulated auto-handled cases / all scheduled cases | Workload driver |
| Human correction rate | Human-corrected predictions / completed prediction reviews | Review friction, sample-specific |
| Verified defect closure | Verified/closed confirmed defects / confirmed defects in stated cohort | QA progress, not quality alone |

Segment decomposition: for mutually exclusive exhaustive groups with observed baseline/current rates r0,r1 and eligible population shares w0,w1, overall rate change = sum[(w1-w0)*(r1+r0)/2 + (r1-r0)*(w1+w0)/2]. First term is mix, second within-segment; exact midpoint identity. If a group is absent in one period, do not invent a rate: isolate entry/exit contributions as current w*r or negative previous w*r and disclose separate treatment. Use unrounded fractions and reconcile to overall change. Mark low-support segments, and report exclusions. Optional rate comparison CI: Wilson for each group; use Newcombe or another justified method for difference, not subtraction of interval endpoints without explanation. For multiple exploratory comparisons note selection/multiplicity limits. Do not infer causality.

SQL guardrails: aggregate items/payments/reviews to intended order grain before joining; assert unique keys and row counts; separate order/item/seller grain; reconcile sums to source; NA for zero denominator. Use deterministic review selection and document tie-break. Include coverage and comparison cohort maturity. Save SQL and query tests.

## 5. Persistent operational data

Adapt to actual repository conventions. Suggested SQLite tables (foreign keys, transactions, version columns, timestamps in UTC, local pseudonymous reviewer IDs):

- `investigations(id, title, question, status, scope_json, metric_ids, evidence_refs_json, observation, hypothesis, alternatives, recommendation, followup_metric, owner, created_at, updated_at)`
- `quality_reviews(id, issue_id, data_version, decision, reason, proposed_action, evidence_ref, reviewer, created_at)` append-only.
- `annotation_revisions(id, case_id, revision, policy_version, labels_json, evidence_json, status, origin, reviewer, reason, created_at)`; explicit origin human/model/template, immutable approved revisions, unique case/revision.
- `prediction_reviews(id, run_id, case_id, variant_id, reviewer, decision, correction_json, rubric_json, error_type, notes, active_seconds, created_at)` append-only; dedup final submissions by idempotency key.
- `defects(id, source_type, source_ref, severity, expected, actual, reproduction, root_cause, status, fix_ref, regression_test_ref, verification_ref, owner, created_at, updated_at)` plus status events.
- `actions(id, evidence_ref, owner, status, priority, rationale, baseline_metric_ref, target_hypothesis, validation_plan, observed_result_ref)`.
- `release_decisions(id, run_id, benchmark_version, gate_config_hash, decision, reviewer, rationale, risk_refs, created_at)`.
- `audit_events(id, entity_type, entity_id, event_type, actor_type, actor_id, before_ref, after_ref, timestamp)` append-only.

Use migrations and safe local access. Do not publish raw review text, identifiers or restricted source data. Do not claim tamper-proof audit/security from basic local logs. Keep immutable saved benchmark manifest and artifacts. Streamlit reruns must not duplicate review rows; no writes without explicit submit. Export reviewed synthetic/aggregate records only. Separate `demo` namespace/data from observed runs. Persist filters and workbench state across reloads where appropriate; no browser secrets.

## 6. Human assignments (required, not delegated to Codex)

The project owner must perform the following after the relevant UI and source evidence exist. Targets can be scaled down honestly. Codex generates queues/templates, not final responses.

H1: Business analysis. Complete three investigations: (a) a month/segment with changed late-delivery rate, (b) delay and low reviews by group, (c) concentration of adverse orders using burden/Pareto. Each includes SQL reference, denominator, at least one alternative explanation, actionable proposal and verification metric. If no meaningful movement exists, report that rather than manufacture anomaly.

H2: Data quality. Manually inspect 15–20 distinct issues or candidate exceptions across multiple rules. Classify valid exceptions vs defects, explain impact, propose at least one rule/transform improvement if supported. Use explicitly labelled fixtures when real defects are insufficient. Verify effect on quality and metric coverage.

H3: Annotation. Manually annotate or substantively verify at least 40–50 benchmark cases before live evaluation; include all seven intents and safety-review cases. Existing model-generated labels stay draft until approved. Conduct blind self-review of 20–30 cases. Record all corrections; freeze only after review. Expand benchmark if time permits, and state actual counts rather than V1's planned 150.

H4: AI output review. Review at least 20 paired cases from comparable runs (40 outputs) using rubric and error taxonomy, or report actual smaller sample. Compare accuracy, evidence, clarity and next-action correctness. Identify top error patterns and propose 1–2 concrete fixes with reproducible cases.

H5: QA. Execute at least 8 manual test scenarios (filter consistency, empty state, annotation save/reload, duplicate submission, wrong/missing evidence, invalid response, defect lifecycle, report export), record expected/actual/evidence. File only actual discovered defects. If none, report no observed defects in tested scope. Link regression test to each confirmed fix.

H6: Decision. Write one-page business analysis memo and AI prototype release recommendation, with KPI evidence, prioritised actions, limitations, and explicit go/conditional/no-go. The human writes/approves the conclusion. Simulated roles are not actual team collaboration.

## 7. Controlled improvement and acceptance

Baseline must be preserved. Select fixes from observed H1–H5 findings; e.g. data join correction or metric eligibility refinement, missing-context routing or output validation, annotation ambiguity clarification. Use dev set for tuning; locked test once per frozen release. If reused to guide fixes, label it regression set and create an untouched holdout if claiming unbiased improvement. Evaluate same cases/config except planned variable, preserve all results including failures. Report measured differences, uncertainty and any trade-off. Do not optimise solely for higher coverage at expense of safety. For business improvements with no intervention data, validate analytical logic and present recommendations as hypotheses, not actual improvements in delivery or customer satisfaction.

Example release comparison template (populate with actual values or NA): `metric | baseline | candidate | delta | n | caveat`. Business report template: `question | observation | evidence | alternative explanation | recommendation | metric to monitor | limitation`. QA evidence: `case/issue | expected | actual | defect | fix | regression result`.

## 8. Milestone order

- M8 audit and baseline: inventory, regression baseline, metric dictionary, migration. Stop for review of audit.
- M9 business analytics redesign: executive and business pages, segment SQL, Pareto, mix decomposition, investigation persistence. Gate H1: real analyst investigations.
- M10 data quality workbench: queues, manual decisions, audit and reconciliation. Gate H2.
- M11 annotation and review studio: queues, editable forms, blind passes, immutable freeze, real reviewed counts. Gate H3 before live model comparison.
- M12 release evaluation and QA: variant comparison, actual run ingestion, review routing analysis, defect lifecycle, manual/automated tests. Gates H4 and H5.
- M13 action tracking, workload scenarios, final evidence package and release recommendation. Gate H6. Optional visual refinement only after analytical correctness.

Each milestone: small commits, tests, migration safety, documentation, demo/real separation. Do not build all at once. Reuse V1 artifact contracts or document backward-compatible adapters. Prioritise M9 and M11 if time is limited; do not require cosmetic completion before manual work starts.

## 9. Acceptance checklist

- Existing V1 capabilities still run or documented limitations are explicit.
- Business pages query real data, show denominators and meaningful comparison scopes; fixture tests verify joins, KPI calculations, zero denominators, segment decomposition and filter consistency.
- Each of six workspaces has useful empty state, evidence drill-down and export where appropriate; no fabricated charts or KPIs.
- A review can be submitted, reopened and inspected after app restart without duplicate writes; test immutable benchmark, draft/human origin, no fake approvals, required fields, version isolation and demo separation.
- At least three human-created investigations and actual review/annotation counts are shown, or outstanding gates are reported as incomplete.
- Real evaluation runs only when credentials/budget allow; mock results clearly marked. Release comparison and regression evidence are reproducible.
- Final deliverables: `docs/v2_baseline_audit.md`, metric dictionary, SQL queries/tests, investigation exports, reviewed case manifest, actual QA/defect report, decision memo, screenshots or demo and updated README. Do not commit raw data or secrets. Report actual accomplishments, not targets.

## 10. Initial Codex instruction

Read the original README and this V2 specification. Audit the current local implementation and saved artifacts first. Do not regenerate V1 or overwrite completed work. Implement M8 only, then report baseline evidence and the smallest incremental changes for M9. After M9, stop at H1 and give me the exact UI steps and evidence I need to analyse myself. Continue milestone by milestone after my review. Never complete human tasks or claim human review on my behalf. Do not fabricate performance gains, business findings, test results, or completed actions.
