import pandas as pd
import streamlit as st
from workflow.benchmark import gate
from workflow.language import bi
from workflow.workspaces import ledger, recent, reviewer, submit, json_download


def compare(a, b):
    if any(a[k] != b[k] for k in ("manifest", "split", "policy", "mode")):
        raise ValueError("Comparison scope mismatch.")
    rows = {r["case_id"]: r for r in a["rows"]}
    if set(rows) != {r["case_id"] for r in b["rows"]}:
        raise ValueError("Different case IDs.")
    return [
        {
            "case_id": r["case_id"],
            "outcome": "win"
            if r["joint"] and not rows[r["case_id"]]["joint"]
            else "loss"
            if not r["joint"] and rows[r["case_id"]]["joint"]
            else "tie",
        }
        for r in b["rows"]
    ]


def legacy(runs):
    st.caption(
        bi(
            "V1 saved synthetic experiments. Human gold, raw generation and policy compliance are unavailable.",
            "V1 已保存的合成实验。人工金标、原始生成文本和政策符合性未记录。",
        )
    )
    names = [r["mode"] for r in runs]
    a, b = st.columns(2)
    base = a.selectbox(
        bi("Reference variant", "参照版本"), names, index=names.index("rules")
    )
    other = b.selectbox(
        bi("Compared variant", "比较版本"), names, index=names.index("enhanced")
    )
    rows = {r["case_id"]: r for r in next(i["rows"] for i in runs if i["mode"] == base)}
    comp = next(i["rows"] for i in runs if i["mode"] == other)
    pairs = [(rows[r["case_id"]]["action_ok"], r["action_ok"]) for r in comp]
    st.write(
        dict(
            n=len(pairs),
            wins=pairs.count((False, True)),
            losses=pairs.count((True, False)),
            ties=sum(a == b for a, b in pairs),
        )
    )
    frame = pd.DataFrame(comp)
    st.dataframe(pd.crosstab(frame.expected, frame.intent))
    st.dataframe(frame.groupby("expected").action_ok.agg(["count", "mean"]))
    st.caption(
        bi(
            "Proxy for incorrect auto routing on completed synthetic cases.",
            "自动分流风险使用已完成合成工单的参考动作错误作为代理。",
        )
    )
    for name in names:
        records = next(i["rows"] for i in runs if i["mode"] == name)
        auto = [r for r in records if not r["needs_review"]]
        st.write(
            dict(
                variant=name,
                auto_n=len(auto),
                auto_errors=sum(not r["action_ok"] for r in auto),
                coverage=len(auto) / len(records),
            )
        )


def render():
    store = ledger("synthetic-benchmark")
    actor = reviewer()
    manifests = recent(store, "freeze")
    if not manifests:
        st.info(
            bi(
                "No reviewed, frozen V2 benchmark. Joint success, release gates and paired V2 results are unavailable.",
                "尚无人工冻结的 V2 基准；联合成功率、版本门槛与 V2 配对结果暂无数据。",
            )
        )
        return
    version = st.selectbox(
        bi("Frozen version", "冻结版本"), list(manifests), format_func=lambda v: v[:16]
    )
    manifest = manifests[version]["data"]
    split = st.selectbox(
        bi("Evaluation split", "评测分区"), ["dev", "regression", "locked"]
    )
    st.code(f"python -m workflow.release {version} {split} rules --actor analyst-01")
    st.caption(
        bi(
            "Use variants basic and candidate in the optional local model environment. Candidate adds examples and a conservative tracking guard.",
            "在可选本地模型环境中可运行 basic、candidate；候选版加入示例提示及保守的物流查询转人工规则。",
        )
    )
    runs = [
        r["data"]
        for r in store.entries("run")
        if r["data"]["manifest"] == version and r["data"]["split"] == split
    ]
    if not runs:
        st.info(
            bi("No execution for this version and split.", "此版本和分区尚无执行结果。")
        )
        return
    st.dataframe([dict(variant=r["variant"], **r["metrics"]) for r in runs])
    selected = st.selectbox(
        bi("Inspect run", "运行明细"),
        runs,
        format_func=lambda r: r["variant"] + " " + r["run_id"][:8],
    )
    frame = pd.DataFrame(selected["rows"])
    frame["prediction"] = [g["intent"] if g else "(missing)" for g in frame.guarded]
    st.dataframe(pd.crosstab(frame.expected, frame.prediction))
    st.dataframe(frame.groupby("expected").joint.agg(["count", "mean"]))
    if split == "dev":
        st.caption(
            bi(
                "Development-only routing sensitivity. Escalating an automatic ticket adds human workload.",
                "仅在开发集比较分流策略；将自动单转人工会增加审核量。",
            )
        )
        status = {c["case_id"]: c["status"] for c in manifest["cases"]}
        sensitivity = []
        for policy in ("as run", "review terminal states", "review all"):
            auto = [
                r
                for r in selected["rows"]
                if r["guarded"]
                and not r["guarded"]["needs_review"]
                and policy != "review all"
                and (
                    policy != "review terminal states"
                    or status[r["case_id"]] not in ("delivered", "canceled")
                )
            ]
            sensitivity.append(
                dict(
                    policy=policy,
                    auto_n=len(auto),
                    coverage=len(auto) / len(frame),
                    auto_error=sum(not r["joint"] for r in auto) / len(auto)
                    if auto
                    else None,
                    missed_required_reviews=sum(r["gold_review"] for r in auto),
                )
            )
        st.dataframe(sensitivity, hide_index=True)
    st.bar_chart(frame.loc[~frame.joint].error.value_counts())
    st.dataframe(
        frame[
            ["case_id", "expected", "prediction", "raw_valid", "joint", "error", "ms"]
        ],
        hide_index=True,
    )
    if len(runs) > 1:
        other = st.selectbox(
            bi("Paired reference", "配对参照"),
            [r for r in runs if r != selected],
            format_func=lambda r: r["variant"] + " " + r["run_id"][:8],
        )
        pairs = pd.DataFrame(compare(other, selected))
        st.write(pairs.outcome.value_counts())
    critical = any(
        r["data"]["severity"] == "critical" and r["data"]["state"] != "closed"
        for r in ledger("operations").entries("defect")
    )
    signal = gate(selected, manifest["gates"], critical)
    st.write(bi("Configured gate", "预设门槛"), signal, manifest["gates"])
    with st.form("release/" + selected["run_id"]):
        choice = st.selectbox(
            bi("Human prototype decision", "人工原型验收"),
            ["insufficient evidence", "reject", "conditional", "approve"],
        )
        reason = st.text_area(
            bi("Rationale, risks and responsibility", "理由、风险与责任角色")
        )
        if st.form_submit_button(bi("Record decision", "记录验收决定")):
            if not reason.strip() or (
                choice == "approve"
                and (signal != "eligible for human review" or split != "locked")
            ):
                st.error(
                    bi(
                        "Approval requires passing locked evidence; rationale required.",
                        "通过需要锁定集满足门槛，所有决定均需理由。",
                    )
                )
            else:
                old = recent(store, "decision").get(selected["run_id"], {"revision": 0})
                submit(
                    store.append,
                    "decision",
                    selected["run_id"],
                    dict(
                        version=version,
                        run=selected["run_id"],
                        gates=manifest["gates"],
                        signal=signal,
                        decision=choice,
                        rationale=reason,
                    ),
                    actor,
                    old["revision"],
                )
    json_download(bi("Export run evidence", "导出运行证据"), selected, "run.json")
