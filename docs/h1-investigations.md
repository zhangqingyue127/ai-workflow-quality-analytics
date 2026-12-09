# H1 · Three analyst investigations

Open the [local dashboard](http://127.0.0.1:8517), select **Business Analytics**, and confirm the sidebar identifies the historical Olist snapshot. Synthetic demo records use a different local investigation database. If the service is stopped, run the command below from the project root.

```powershell
.\.venv\Scripts\python.exe -m streamlit run dashboard.py --server.address 127.0.0.1 --server.port 8517
```

### A. Explain a change in the late delivery rate

1. Start with purchase dates 2018-08-01 through 2018-08-31 and reference start 2018-07-01, or choose another pair of nonoverlapping equal-length periods. Click **Apply**. Check both eligible counts in **Metric definitions and coverage**.
2. Choose **State** and **Late delivery**. In **Segment comparison**, inspect current and reference counts, rates and shares. Compare the sum of mix, within-state and entry/exit contributions with the overall change. Choose one segment to examine in the masked examples table.
3. Record what changed, a plausible explanation, an alternative, and a metric for follow-up. A small or inconclusive change is a valid result.

### B. Investigate low reviews and delivery severity

1. Choose your purchase cohort and state scope, then click **Apply**. Open **Customer experience**. Compare on-time and late groups, then select **State** or **Purchase month** and inspect the delay bands.
2. Record low-review numerators, reviewed-order denominators, review coverage and Wilson intervals for the groups you compare. Check how many observations contribute to the longest-delay group. Explore a second stratum to see whether the relationship changes. Use the cohort summary for the retrospective V2 and historical V1 definitions.
3. Identify a competing explanation or selection effect and state what new evidence you would need before acting.

### C. Choose an operational priority

1. Choose **Late delivery** or **Low review**, then select **State** or **Primary seller**. In **Segment comparison**, inspect adverse-order counts and cumulative share. The default rate ranking requires 30 current eligible orders; the full table retains all segments.
2. Compare at least two segments on both burden and rate. Inspect masked examples and use **Download aggregate CSV** if useful. Record why one merits attention and how you would verify a proposed action.

### Save and export each investigation

Open **Investigation workbench → New**, enter your title and question, and write your own notes. Choose **Save investigation**. The saved draft includes the active cohort, reference period, state, dimension, outcome, threshold, query ID, snapshot identity and aggregate evidence. Reopen the named record to inspect the pinned tables. Saving edits retains the original evidence. Start a new investigation if you need a different evidence scope.

Move from **Draft** to **Reviewed** when the observation, hypothesis, alternative explanation and follow-up metric are complete. **Action proposed** requires a recommendation. Only close a case when you have a verification reference. Use **Export report, chart and evidence** to download a ZIP containing Markdown, a burden chart and the original aggregate JSON. There is no requirement to claim an intervention worked or to close an investigation at H1.
