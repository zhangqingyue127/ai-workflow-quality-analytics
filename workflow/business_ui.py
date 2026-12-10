"""Streamlit business workspaces for historical and synthetic order snapshots."""

import hashlib
import json
import uuid
from datetime import date, timedelta
from pathlib import Path

import duckdb
import pandas as pd
import streamlit as st

from workflow.business import (
    DIMENSIONS,
    OUTCOMES,
    monthly,
    percent,
    prepare,
    scope,
    segments,
    summary,
    wilson,
)
from workflow.language import formatter, tr, bi, display_frame
from workflow.analytics import OLIST_ID
from workflow.investigations import FIELDS, STATES, export, history, records, save

ROOT = Path(__file__).resolve().parents[1]
SQL = ROOT / "sql/m9_cohort.sql"
AUDITED_DB = "c7b589bbb5e8b6fe6b7e4a0e23103cb3e9f1fa07ef0d55737fe7dab589b47706"


@st.cache_data(show_spinner=False)
def load_snapshot(path, stamp, query):
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    with duckdb.connect(str(path), read_only=True) as conn:
        frame = prepare(conn.execute(query).df())
        tables = {t for (t,) in conn.execute("SHOW TABLES").fetchall()}
        mode = (
            "Historical Olist (M8 verified)"
            if digest == AUDITED_DB
            else "Custom snapshot (source unverified)"
        )
        if "snapshot_origin" in tables:
            digest, mode = conn.execute(
                "SELECT snapshot_id,mode FROM snapshot_origin"
            ).fetchall()[0]
        elif digest == AUDITED_DB:
            digest = OLIST_ID
    if frame.order_ref.duplicated().any():
        raise ValueError("Duplicate order reference in analytical cohort.")
    return frame, digest, mode


def filters(df):
    first, last = df.purchased.min().date(), df.purchased.max().date()
    end = (
        date(2018, 8, 31)
        if first <= date(2018, 8, 1) <= date(2018, 8, 31) <= last
        else last
    )
    start = max(first, end.replace(day=1))
    default = (start, end, start - timedelta(days=(end - start).days + 1), "All")
    if "active_scope" not in st.session_state:
        st.session_state.active_scope = default
    active = st.session_state.active_scope
    generation = str(st.session_state.get("filter_generation", 0))
    with st.sidebar.form("business_filters" + generation):
        lo = st.date_input(
            tr("Purchase start"),
            active[0],
            min_value=date(2000, 1, 1),
            max_value=date(2100, 1, 1),
            key="lo" + generation,
        )
        hi = st.date_input(
            tr("Purchase end"),
            active[1],
            min_value=date(2000, 1, 1),
            max_value=date(2100, 1, 1),
            key="hi" + generation,
        )
        ref = st.date_input(
            tr("Reference start"),
            active[2],
            min_value=date(2000, 1, 1),
            max_value=date(2100, 1, 1),
            key="ref" + generation,
        )
        states = ["All"] + sorted(df.state.unique())
        selected = st.selectbox(
            tr("Destination state"),
            states,
            index=states.index(active[3]),
            key="state" + generation,
            format_func=formatter(),
        )
        apply = st.form_submit_button(tr("Apply"))
        reset = st.form_submit_button(tr("Reset"))
    if reset:
        st.session_state.active_scope = default
        st.session_state["filter_generation"] = (
            st.session_state.get("filter_generation", 0) + 1
        )
        st.rerun()
    if apply:
        if hi < lo or ref + (hi - lo) >= lo:
            st.sidebar.error(
                tr(
                    "Choose an ordered current range and a preceding, nonoverlapping reference."
                )
            )
        else:
            st.session_state.active_scope = (lo, hi, ref, selected)
    lo, hi, ref, state = st.session_state.active_scope
    ref_end = ref + (hi - lo)
    st.caption(
        bi(
            f"Purchase cohort {lo} – {hi} · reference {ref} – {ref_end} · {state} · historical outcomes as recorded",
            f"下单时段 {lo} – {hi} · 对照期 {ref} – {ref_end} · {tr(state)} · 历史订单快照",
        )
    )
    if ref < first or hi > last or lo < first or ref_end > last:
        st.warning(
            tr(
                "A selected period extends beyond the snapshot. The comparison has incomplete date coverage."
            )
        )
    if any(
        pd.Timestamp(d).to_period("M")
        in {pd.Timestamp(first).to_period("M"), pd.Timestamp(last).to_period("M")}
        for d in (lo, hi, ref, ref_end)
    ):
        st.caption(
            tr(
                "Snapshot boundary months may be incomplete; later purchase cohorts may have immature outcomes."
            )
        )
    return (
        scope(df, lo, hi, state),
        scope(df, ref, ref_end, state),
        dict(
            start=str(lo),
            end=str(hi),
            reference=str(ref),
            reference_end=str(ref_end),
            state=state,
        ),
    )


def fmt_rate(k, n):
    return f"{percent(k, n):.2f}%" if n else "N/A"


def trends(data, params):
    trend = monthly(data, params["start"], params["end"])
    for col in ("orders", "Late delivery %", "Low review %"):
        st.write(tr(col))
        if col == "orders":
            st.bar_chart(display_frame(trend[[col]]))
        else:
            st.line_chart(display_frame(trend[[col]]))
    st.dataframe(display_frame(trend))
    st.caption(
        tr(
            "Rates use the eligible counts shown per month. Months without observed orders have zero volume and undefined rates."
        )
    )
    status = (
        data.groupby(["month", "order_status"]).size().rename("orders").reset_index()
    )
    st.dataframe(display_frame(status), hide_index=True)
    return trend


def experience(data, dim):
    rows = []
    for (group, band), g in data.loc[data.delay_band.notna()].groupby(
        [dim, "delay_band"], observed=True
    ):
        k, n = int(g.low_count.sum()), int(g.review_n.sum())
        lb, ub = wilson(k, n)
        rows.append(
            dict(
                segment=group,
                delay=str(band),
                orders=len(g),
                reviewed=n,
                low=k,
                low_pct=percent(k, n),
                lower95=lb,
                upper95=ub,
                coverage_pct=percent(n, len(g)),
                selected_mean_rating=g.rating.mean(),
                v1_mean_order_rating=g.legacy_rating.mean(),
                v1_low_pct=percent(g.legacy_low.sum(), g.legacy_rating.count()),
            )
        )
    return pd.DataFrame(rows)


def workbench(path, saved, params, evidence):
    st.caption(
        bi(
            "Choose a saved title below to edit it. For a new draft, enter a title and question, then click Save investigation at the bottom.",
            "查看草稿：在下方“打开已保存的调查”中选择标题。新建草稿：填写标题和问题，点击表单底部的“保存调查”。",
        )
    )
    options = {r["id"]: r for r in saved}
    names = {i: row['title']+' · '+tr(row['status']) for i,row in options.items()}
    names['New'] = tr('New')
    chosen = st.selectbox(
        tr("Open investigation"),
        ["New"] + list(options),
        key="open_investigation",
        format_func=names.__getitem__,
    )
    record = options.get(chosen)
    if record:
        st.caption(
            tr(
                "Saved evidence is pinned to the original scope, independently of the sidebar."
            )
        )
        st.json(json.loads(record["scope"]), expanded=False)
        with st.expander(tr("Revision history (UTC)")):
            st.dataframe(display_frame(history(path, chosen)), hide_index=True)
        with st.expander(tr("Pinned evidence tables")):
            for label, rows in json.loads(record["evidence"]).items():
                if isinstance(rows, list):
                    st.write(tr(label))
                    st.dataframe(display_frame(pd.DataFrame(rows)), hide_index=True)
        st.download_button(
            tr("Export report, chart and evidence"),
            export(record, tr),
            file_name=f"investigation-{chosen}.zip",
        )
    defaults = json.loads(record["fields"]) if record else {}
    # Tie editor state to the revision the analyst opened.
    if "draft_token" not in st.session_state:
        st.session_state.draft_token = str(uuid.uuid4())
    form_id = chosen if record else st.session_state.draft_token
    revision_key = "editor_" + form_id
    if revision_key not in st.session_state:
        st.session_state[revision_key] = record["version"] if record else 0
    version = st.session_state[revision_key]
    with st.form("investigation_" + form_id + "_" + str(version)):
        title = st.text_input(
            tr("Investigation title"),
            value=record["title"] if record else "",
            key=f"title-{form_id}-{version}",
        )
        current = record["status"] if record else "Draft"
        allowed = (
            STATES[STATES.index(current) : STATES.index(current) + 2]
            if record
            else ["Draft"]
        )
        state = st.selectbox(
            tr("Investigation status"),
            allowed,
            format_func=formatter(),
            key=f"status-{form_id}-{version}",
        )
        fields = {
            k: st.text_area(
                tr(k.replace("_", " ").title()),
                defaults.get(k, ""),
                key=f"note-{form_id}-{version}-{k}",
            )
            for k in FIELDS
        }
        submitted = st.form_submit_button(
            tr("Save investigation"), disabled=current == "Closed"
        )
    if submitted:
        try:
            save(path, form_id, version, title, state, fields, params, evidence)
        except ValueError as exc:
            st.error(tr(str(exc)))
        else:
            del st.session_state[revision_key]
            if not record:
                del st.session_state.draft_token
            st.session_state["saved_notice"] = title
            st.rerun()


def render(page, database):
    if not database.exists():
        st.info(tr("Build the DuckDB snapshot using the project runbook."))
        return
    query = SQL.read_text(encoding="utf-8")
    df, digest, mode = load_snapshot(database, database.stat().st_mtime_ns, query)
    if df.empty:
        st.info(tr("No orders in this snapshot."))
        return
    queue = database.parent / ("investigations-" + digest[:16] + ".sqlite")
    saved = records(queue)
    st.sidebar.caption(
        bi(
            f"{mode} · {digest[:12]} · {len(saved)} saved investigations",
            f"{tr(mode)} · {digest[:12]} · 已保存 {len(saved)} 条调查",
        )
    )
    from workflow.ledger import Ledger
    quality = Ledger(database.parent / "operations.sqlite", "quality-historical")
    audits = [r for r in quality.entries("audit") if r["data"]["source"]==digest]
    if audits:
        report=audits[-1]["data"]
        resolved={r["data"]["issue"] for r in quality.entries("quality_review") if r["data"]["version"]==report["version"] and r["data"]["resolved"]}
        pending=sum(i["id"] not in resolved for i in report["issues"])
        st.sidebar.caption(bi(f"Pending findings: {pending}",f"待处理质量异常：{pending}"))
    defects=Ledger(database.parent / "operations.sqlite","operations").entries("defect")
    st.sidebar.caption(bi("Open QA defects: ","待处理测试缺陷：")+str(sum(r["data"]["state"]!="closed" for r in defects)))
    if "saved_notice" in st.session_state:
        st.success(bi("Saved: ", "已保存：") + st.session_state.pop("saved_notice"))
    cur, ref, params = filters(df)
    st.caption(
        bi(
            f"Source: DuckDB order_facts, orders, items and reviews · snapshot {df.purchased.min():%Y-%m-%d} – {df.purchased.max():%Y-%m-%d}",
            f"数据来源：DuckDB 订单、明细及评价 · 快照 {df.purchased.min():%Y-%m-%d} – {df.purchased.max():%Y-%m-%d}",
        )
    )
    a, b = summary(cur), summary(ref)
    if not len(cur) or not len(ref):
        st.info(
            tr(
                "A cohort is empty. Rates and rate changes without an eligible denominator are unavailable."
            )
        )
    with st.expander(tr("Metric definitions and coverage")):
        st.write(
            tr(
                "One row per purchased order. Late = actual delivery date after promised date among delivered orders with valid chronology. Low = latest valid rating ≤2, ordered by answer time, creation time and review ID. V1 used the order-average rating. Payment is recorded BRL including freight. Wilson intervals are descriptive 95% intervals for a group; exploratory comparisons do not establish cause."
            )
        )
        st.dataframe(
            display_frame(pd.DataFrame([a, b], index=["Current", "Reference"]))
        )
        st.caption(
            tr(
                "Eligible counts: delivery_n, review_n, paid_n. Seller uses largest order merchandise subtotal, then lowest seller ID. State and primary seller are mutually exclusive within each order."
            )
        )
    if page == "Executive Overview":
        cols = st.columns(3)
        delta = a["orders"] - b["orders"]
        rel = (
            f"{100 * delta / b['orders']:+.1f}%"
            if b["orders"]
            else bi("relative change N/A", "相对变化不可用")
        )
        cols[0].metric(tr("Orders"), f"{a['orders']:,}", f"{delta:+,} ({rel})")
        for col, (metric, (k, n)) in zip(cols[1:], OUTCOMES.items()):
            diff = percent(a[k], a[n]) - percent(b[k], b[n])
            col.metric(
                tr(metric),
                fmt_rate(a[k], a[n]),
                f"{diff:+.2f} " + bi("pp", "个百分点") if pd.notna(diff) else "N/A",
            )
            col.caption(
                bi(f"{a[k]:,} / {a[n]:,} eligible", f"{a[k]:,} / {a[n]:,} 笔有效订单")
            )
        st.write(
            bi(
                f"Recorded payments: {a['paid_brl']:,.2f} BRL",
                f"记录支付额：{a['paid_brl']:,.2f} 巴西雷亚尔",
            )
            if a["paid_n"]
            else bi("Recorded payments: N/A", "记录支付额：无数据")
        )
        st.caption(
            bi(
                f"Payment coverage {a['paid_n']:,} / {a['orders']:,}",
                f"支付覆盖：{a['paid_n']:,} / {a['orders']:,}",
            )
        )
        trends(cur, params)
    dim_name = st.selectbox(
        tr("Segment dimension"), list(DIMENSIONS), format_func=formatter(), key="segment_dim"
    )
    dim = DIMENSIONS[dim_name]
    outcome = st.selectbox(
        tr("Adverse outcome"), list(OUTCOMES), format_func=formatter(), key="outcome"
    )
    comp = segments(cur, ref, dim, outcome)
    params.update(
        dimension=dim,
        outcome=outcome,
        snapshot=digest,
        mode=mode,
        query_id="M9-COHORT-1",
        metric_ids=[
            "order_volume",
            "late_rate",
            "low_review_v2",
            "low_review_v1",
            "late_burden",
            "review_coverage",
            "recorded_payment",
        ],
        sql_sha256=hashlib.sha256(query.encode()).hexdigest(),
    )
    if page == "Executive Overview":
        st.subheader(tr("Priority segments by current adverse order count"))
        st.dataframe(display_frame(comp.head(10)), hide_index=True)
        if len(comp):
            drill = st.selectbox(tr("Inspect segment"), comp.segment.head(10))
            st.dataframe(
                display_frame(
                    cur.loc[
                        (cur[dim] == drill) & (cur[OUTCOMES[outcome][0]] == 1),
                        ["order_ref", "purchased", "state", "delay_days", "rating"],
                    ].head(20)
                ),
                hide_index=True,
            )
        st.subheader(tr("Investigation queue"))
        if saved:
            st.dataframe(
                display_frame(
                    [
                        dict(
                            title=r["title"],
                            status=r["status"],
                            next_review=json.loads(r["fields"]).get("next_review"),
                        )
                        for r in saved
                    ]
                )
            )
        else:
            st.caption(tr("No investigations saved for this snapshot."))
        st.subheader(tr("AI evaluation · synthetic V1 benchmark"))
        run = st.selectbox(
            tr("Saved variant"), ["rules", "basic", "enhanced"], format_func=formatter()
        )
        path = ROOT / "docs/evaluation" / (run + ".json")
        if path.exists():
            rows = json.loads(path.read_text(encoding="utf-8"))["rows"]
            st.write(
                bi(
                    f"{run} · review workload {sum(r['needs_review'] for r in rows)}/{len(rows)} · joint success and policy-verified unsafe handling unavailable.",
                    f"{tr(run)} · 转人工 {sum(r['needs_review'] for r in rows)}/{len(rows)} · 联合成功率和经审核的错误自动处理率暂无数据。",
                )
            )
        st.caption(
            bi(
                "Open Model Evaluation in the sidebar for the saved benchmark.",
                "在侧栏打开模型评测查看完整测试结果。",
            )
        )
        return
    trend_tab, fulfil, cx, segment, investigation = st.tabs(
        [
            tr(name)
            for name in [
                "Trends",
                "Fulfilment",
                "Customer experience",
                "Segment comparison",
                "Investigation workbench",
            ]
        ],
        default=tr("Investigation workbench")
        if st.session_state.get("workbench_visit")
        else tr("Trends"),
        key="business_tabs_"
        + str(st.session_state.get("workbench_visit", 0))
        + bi("_en", "_zh"),
    )
    with trend_tab:
        trend = trends(cur, params)
    with fulfil:
        durations = cur[["delivery_days", "processing_days", "shipping_days"]]
        times = durations.quantile([0.5, 0.9]).T.rename(
            columns={0.5: "p50_days", 0.9: "p90_days"}
        )
        times["eligible"] = durations.count()
        st.dataframe(display_frame(times))
        st.caption(
            tr(
                "Delivery: purchase to arrival; processing: purchase to carrier handoff; shipping: handoff to arrival. Each interval excludes missing or reversed endpoints."
            )
        )
        st.dataframe(
            display_frame(cur.delay_band.value_counts(sort=False).rename("orders"))
        )
    with cx:
        st.write(tr("Selected review score distribution"))
        st.bar_chart(
            display_frame(
                cur.rating.dropna()
                .astype(int)
                .value_counts()
                .sort_index()
                .rename("orders")
            )
        )
        st.write(
            bi(
                f"Current low-review rate: {fmt_rate(a['low_count'], a['review_n'])} · V1 mean-rating rate: {fmt_rate(a['legacy_low'], a['review_n'])}",
                f"本期低评分率：{fmt_rate(a['low_count'], a['review_n'])} · V1 均分口径：{fmt_rate(a['legacy_low'], a['review_n'])}",
            )
        )
        cx_data = experience(cur, dim)
        # Pool all overdue bins for the on-time versus late comparison.
        pooled = cur.loc[cur.delivery_n.eq(1)].copy()
        pooled["delivery_group"] = pooled.delay_days.gt(0).map(
            {True: "Late", False: "On time"}
        )
        pooled["cohort"] = "All"
        overall = experience(pooled.assign(delay_band=pooled.delivery_group), "cohort")
        st.dataframe(display_frame(overall), hide_index=True)
        st.write(bi("All selected orders by delay band", "所选订单按延迟天数分组"))
        st.caption(
            bi(
                "Low-review rate = low / reviewed. Compare the point estimates across bands, then read both Wilson limits to assess precision.",
                "低评分率 = 低分订单数 ÷ 有评价订单数。先按延迟天数比较各组比例，再结合区间上下限判断精度。",
            )
        )
        st.dataframe(
            display_frame(experience(cur.assign(cohort="All"), "cohort")),
            hide_index=True,
        )
        st.write(bi("By segment and delay band", "按所选维度与延迟时长细分"))
        st.dataframe(display_frame(cx_data), hide_index=True)
    with segment:
        st.write(tr("Burden and cumulative share"))
        st.caption(
            tr(
                "Current adverse orders, descending. Counts remain visible for small groups. Default table order is burden, not rate."
            )
        )
        chart = comp.head(25).set_index("segment")
        st.bar_chart(display_frame(chart["adverse1"]), sort=False)
        ranked = chart.reset_index().assign(burden_rank=range(1, len(chart) + 1))
        st.line_chart(
            display_frame(ranked), x=tr("burden_rank"), y=tr("cumulative_share_pct")
        )
        st.caption(
            tr(
                "Charts show the first 25 segments. Cumulative share uses all adverse orders."
            )
        )
        st.dataframe(
            display_frame(
                comp.sort_values(
                    "contribution_pp", key=lambda s: s.abs(), ascending=False
                )
            ),
            hide_index=True,
        )
        st.download_button(
            tr("Download aggregate CSV"),
            comp.to_csv(index=False),
            "segment-comparison.csv",
        )
        st.caption(
            tr(
                "0 = reference, 1 = current. Mix shares sum to one in each eligible cohort. Contributions are percentage points. Entry/exit groups have no cross-period rate estimate. Groups below 30 eligible orders are flagged."
            )
        )
        if dim == "month":
            st.caption(
                tr(
                    "Calendar months absent from the other period contribute through entry/exit. Use State to compare recurring groups across months."
                )
            )
        k, n = OUTCOMES[outcome]
        delta = percent(a[k], a[n]) - percent(b[k], b[n])
        if pd.notna(delta):
            st.write(
                bi(
                    f"Overall change {delta:+.4f} pp · sum of segment contributions {comp.contribution_pp.sum():+.4f} pp",
                    f"整体变化 {delta:+.4f} 个百分点 · 各组贡献合计 {comp.contribution_pp.sum():+.4f} 个百分点",
                )
            )
        cutoff = st.number_input(
            tr("Minimum current eligible orders for rate ranking"),
            min_value=1,
            value=30,
        )
        st.dataframe(
            display_frame(
                comp.loc[
                    comp.n1 >= cutoff, ["segment", "n1", "adverse1", "rate1"]
                ].sort_values("rate1", ascending=False)
            ),
            hide_index=True,
        )
        if len(comp):
            group = st.selectbox(tr("Masked adverse order examples"), comp.segment)
            st.dataframe(
                display_frame(
                    cur.loc[
                        (cur[dim] == group) & (cur[OUTCOMES[outcome][0]] == 1),
                        ["order_ref", "purchased", "state", "delay_days", "rating"],
                    ].head(20)
                ),
                hide_index=True,
            )
    with investigation:
        params["ranking_min_n"] = cutoff
        evidence = json.dumps(
            dict(
                segments=json.loads(comp.to_json(orient="records")),
                scope=params,
                cohorts=json.loads(
                    pd.DataFrame(
                        [dict(cohort="Current", **a), dict(cohort="Reference", **b)]
                    ).to_json(orient="records")
                ),
                trends=json.loads(trend.reset_index().to_json(orient="records")),
                experience=json.loads(cx_data.to_json(orient="records")),
                pooled=json.loads(overall.to_json(orient="records")),
                durations=json.loads(times.reset_index().to_json(orient="records")),
            ),
            sort_keys=True,
        )
        workbench(queue, saved, params, evidence)
