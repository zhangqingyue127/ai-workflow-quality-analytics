import json
from collections import Counter
import pandas as pd
import streamlit as st
from workflow.investigations import records
from workflow.language import bi
from workflow.operations import LIFECYCLE, advance, workload
from workflow.workspaces import (
    ROOT,
    ART,
    ledger,
    recent,
    reviewer,
    submit,
    json_download,
)

SCENARIOS = [
    "Filter and comparison consistency",
    "Empty cohort",
    "Annotation save and reopen",
    "Repeated submission",
    "Missing evidence",
    "Invalid model response",
    "Defect lifecycle",
    "Evidence export",
]


def sources():
    refs = []
    from workflow.analytics import OLIST_ID

    for r in records(ART / ("investigations-" + OLIST_ID[:16] + ".sqlite")):
        refs.append("historical-investigation/" + r["id"])
    for ns, kind in [
        ("quality-historical", "quality_review"),
        ("synthetic-benchmark", "prediction_review"),
        ("operations", "manual_test"),
        ("operations", "defect"),
    ]:
        refs.extend(kind + "/" + r["id"] for r in ledger(ns).entries(kind))
    return refs


def defects(store, actor, receipt):
    all_defects = recent(store, "defect")
    refs = sources()
    with st.expander(bi("File a reproduced defect", "登记已复现的缺陷")):
        if not refs:
            st.info(bi("No source evidence is available yet.", "暂无可引用的源证据。"))
        else:
            with st.form("new_defect", clear_on_submit=True):
                source = st.selectbox(
                    bi("Evidence source", "证据来源"), refs, key="defect_source"
                )
                vals = {
                    k: st.text_input(bi(en, zh))
                    for k, en, zh in [
                        ("title", "Defect title", "缺陷标题"),
                        ("actual", "Observed", "实际结果"),
                        ("expected", "Expected", "预期结果"),
                        ("reproduction", "Reproduction steps", "复现步骤"),
                        ("owner", "Owner role", "负责角色"),
                    ]
                }
                severity = st.selectbox(
                    bi("Defect severity", "缺陷严重度"),
                    ["medium", "low", "high", "critical"],
                )
                if st.form_submit_button(bi("File defect", "登记缺陷")):
                    if not all(v.strip() for v in vals.values()):
                        st.error(bi("Complete all fields.", "请填写全部字段。"))
                    else:
                        from workflow.ledger import fingerprint

                        submit(
                            store.append,
                            "defect",
                            fingerprint([source, vals["title"], vals["reproduction"]])[
                                :20
                            ],
                            dict(vals, source=source, state="open", severity=severity),
                            actor,
                        )
    if not all_defects:
        st.info(bi("No human-filed defects.", "当前没有人工登记的缺陷。"))
        return
    row = st.selectbox(
        bi("Defect to inspect", "查看缺陷"),
        list(all_defects.values()),
        format_func=lambda r: r["data"]["title"],
    )
    st.json(row["data"])
    passed = [t["test"] for t in receipt.get("tests", []) if t["status"] == "passed"]
    with st.form("transition/" + row["id"] + str(row["revision"])):
        state = st.selectbox(
            bi("Next state", "下一状态"), LIFECYCLE[row["data"]["state"]]
        )
        cause = st.text_input(bi("Root cause", "根因"), row["data"].get("cause", ""))
        fix = st.text_input(
            bi("Fix commit or artifact", "修复提交或产物"), row["data"].get("fix", "")
        )
        test = st.selectbox(
            bi("Passing test from recorded execution", "已执行并通过的回归用例"),
            [""] + passed,
        )
        verification = st.text_area(
            bi("Verification evidence or reopening reason", "验证证据或重开理由")
        )
        if st.form_submit_button(bi("Record transition", "记录状态变更")):
            submit(
                advance,
                store,
                row,
                state,
                dict(
                    cause=cause,
                    fix=fix,
                    test=test,
                    test_result="passed" if test in passed else "unavailable",
                    verification=verification,
                    verification_run=receipt.get("code_sha256"),
                ),
                actor,
            )
    st.dataframe(
        [
            {
                "revision": r["revision"],
                "state": r["data"]["state"],
                "utc": r["created"],
            }
            for r in store.entries("defect", False)
            if r["id"] == row["id"]
        ]
    )


def actions(store, actor):
    saved = recent(store, "action")
    if saved:
        st.dataframe(
            [
                dict(id=r["id"], **r["data"])
                for r in sorted(
                    saved.values(),
                    key=lambda r: ["high", "medium", "low"].index(
                        r["data"]["priority"]
                    ),
                )
            ],
            hide_index=True,
        )
    refs = sources()
    if not refs:
        st.info(
            bi(
                "Create source evidence before proposing an action.",
                "提出行动前需有可引用的证据。",
            )
        )
        return
    key = st.selectbox(bi("Select action", "选择行动"), ["New"] + list(saved))
    old = saved.get(key, {"data": {}, "revision": 0})
    data = old["data"]
    with st.form("action/" + key + str(old["revision"])):
        source = st.selectbox(
            bi("Linked evidence", "关联证据"),
            refs,
            index=refs.index(data["source"]) if data.get("source") in refs else 0,
        )
        fields = {}
        for name, en, zh in [
            ("title", "Action title", "行动标题"),
            ("owner", "Responsible role", "责任角色"),
            ("baseline", "Baseline metric and period", "基线指标与期间"),
            ("hypothesis", "Target hypothesis", "目标假设"),
            ("plan", "Validation plan", "验证计划"),
            (
                "priority_reason",
                "Burden, severity, effort and prioritisation rationale",
                "影响规模、严重度、工作量和优先理由",
            ),
            (
                "observed",
                "Observed outcome evidence (if available)",
                "实测结果证据（若有）",
            ),
        ]:
            fields[name] = st.text_input(bi(en, zh), value=data.get(name, ""))
        priorities = ["high", "medium", "low"]
        priority = st.selectbox(
            bi("Analyst priority", "人工优先级"),
            priorities,
            index=priorities.index(data.get("priority", "medium")),
        )
        states = ["proposed", "in progress", "verified"]
        state = st.selectbox(
            bi("Action status", "行动状态"),
            states,
            index=states.index(data.get("state", "proposed")),
        )
        if st.form_submit_button(bi("Save action", "保存行动")):
            if any(not v.strip() for k, v in fields.items() if k != "observed") or (
                state == "verified" and not fields["observed"].strip()
            ):
                st.error(
                    bi(
                        "Complete the plan; verified status requires outcome evidence.",
                        "请补全计划；验证完成需提供实际证据。",
                    )
                )
            else:
                from workflow.ledger import fingerprint

                uid = (
                    fingerprint([source, fields["title"]])[:20] if key == "New" else key
                )
                submit(
                    store.append,
                    "action",
                    uid,
                    dict(fields, source=source, state=state, priority=priority),
                    actor,
                    old["revision"],
                )


def simulation():
    st.caption(
        bi(
            "Monthly scenario; hours and labour values are estimates.",
            "月度假设情景；工时与人工成本均为估算。",
        )
    )
    volume = st.number_input(bi("Monthly tickets", "每月工单数"), 1, 1000000, 1000)
    coverage = st.slider(bi("Assumed auto coverage", "假设自动覆盖率"), 0.0, 1.0, 0.6)
    error = st.slider(
        bi("Assumed error among automatic tickets", "假设自动处理错误率"),
        0.0,
        1.0,
        0.05,
    )
    runs = [
        r
        for r in ledger("synthetic-benchmark").entries("run")
        if r["data"]["metrics"]["auto_n"]
    ]
    if runs:
        use = st.selectbox(
            bi("Coverage and error data", "覆盖率和错误率来源"),
            ["scenario"] + [r["id"] for r in runs],
        )
        if use != "scenario":
            metrics = next(r["data"]["metrics"] for r in runs if r["id"] == use)
            coverage, error = metrics["auto_coverage"], metrics["auto_error"]
    manual = st.number_input(bi("Manual minutes", "纯人工分钟"), 0.0, 240.0, 5.0)
    review = st.number_input(
        bi("Escalation minutes", "转人工审核分钟"), 0.0, 240.0, 4.0
    )
    oversight = st.number_input(
        bi("Automatic oversight minutes", "自动单监督分钟"), 0.0, 240.0, 1.0
    )
    rework = st.number_input(
        bi("Extra minutes per auto error", "错误返工分钟"), 0.0, 480.0, 10.0
    )
    hourly = st.number_input(
        bi("Assumed hourly labour cost", "假设每小时人工成本"), 0.0, 10000.0, 0.0
    )
    result = workload(volume, coverage, error, manual, review, oversight, rework)
    st.dataframe(pd.DataFrame([result]))
    threshold = result["break_even_error"]
    if threshold is not None:
        st.caption(
            bi(
                "Break-even error is a fraction; outside [0,1] means no crossing in the feasible range.",
                "盈亏平衡错误率为小数，超出 [0,1] 表示可行范围内没有交点。",
            )
        )
    st.write(
        bi("Estimated labour cost difference", "估计人工成本差额"),
        round(result["saved_hours"] * hourly, 2),
    )
    st.line_chart(
        pd.DataFrame(
            [
                dict(
                    coverage=i / 10,
                    **workload(
                        volume, i / 10, error, manual, review, oversight, rework
                    ),
                )
                for i in range(11)
            ]
        ),
        x="coverage",
        y=["baseline_hours", "assisted_hours"],
    )


def render():
    store = ledger("operations")
    actor = reviewer()
    a, b, c, d, e = st.tabs(
        [
            bi("Defects", "缺陷"),
            bi("Test evidence", "测试记录"),
            bi("Actions", "改进任务"),
            bi("Workload scenario", "工时情景"),
            bi("Decision memo", "决策报告"),
        ]
    )
    path = ROOT / "docs/qa/latest.json"
    receipt = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    with a:
        defects(store, actor, receipt)
    with b:
        if receipt:
            st.json({k: v for k, v in receipt.items() if k != "tests"})
            st.write(dict(Counter(t["status"] for t in receipt["tests"])))
            st.dataframe(receipt["tests"], hide_index=True)
        else:
            st.info(bi("No recorded run.", "暂无测试执行记录。"))
        st.subheader(bi("Manual test evidence", "手工测试证据"))
        scenario = st.selectbox(bi("Manual scenario", "人工测试场景"), SCENARIOS)
        old = recent(store, "manual_test").get(scenario, {"revision": 0})
        with st.form("manual/" + scenario):
            expected = st.text_input(bi("Expected outcome", "预期结果"))
            actual = st.text_input(bi("Actual outcome", "实际结果"))
            evidence = st.text_input(bi("Evidence reference", "证据引用"))
            outcome = st.radio(
                bi("Manual result", "人工结果"), ["passed", "failed", "blocked"]
            )
            if st.form_submit_button(bi("Sign manual result", "签署手工测试结果")):
                if not all(v.strip() for v in [expected, actual, evidence]):
                    st.error(bi("Evidence required.", "需要填写预期、实际结果及证据。"))
                else:
                    submit(
                        store.append,
                        "manual_test",
                        scenario,
                        dict(
                            expected=expected,
                            actual=actual,
                            evidence=evidence,
                            outcome=outcome,
                        ),
                        actor,
                        old["revision"],
                    )
        st.dataframe(
            [dict(scenario=r["id"], **r["data"]) for r in store.entries("manual_test")]
        )
    with c:
        actions(store, actor)
    with d:
        simulation()
    with e:
        memo = recent(store, "memo").get("business", {"revision": 0, "data": {}})
        with st.form("memo" + str(memo["revision"])):
            body = st.text_area(
                bi(
                    "Analyst memo: question, evidence, alternatives, action and limitations",
                    "分析备忘录：问题、证据、替代解释、行动与局限",
                ),
                memo["data"].get("body", ""),
            )
            if st.form_submit_button(bi("Save memo", "保存备忘录")):
                if body.strip():
                    submit(
                        store.append,
                        "memo",
                        "business",
                        dict(body=body),
                        actor,
                        memo["revision"],
                    )
        package = {
            kind: store.entries(kind)
            for kind in ("memo", "action", "defect", "manual_test")
        }
        package["release_decisions"] = ledger("synthetic-benchmark").entries("decision")
        package["qa_receipt"] = {k: v for k, v in receipt.items() if k != "tests"}
        json_download(
            bi("Export local decision package", "导出本地决策资料包"),
            package,
            "decision-package.json",
        )
