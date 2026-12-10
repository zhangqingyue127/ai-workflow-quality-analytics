import streamlit as st
from workflow.governance import generate
from workflow.language import bi
from workflow.workspaces import ROOT, ledger, recent, reviewer, submit


def save_review(
    store, uid, version, issue, decision, reason, action, evidence, actor, rev
):
    if not reason.strip() or not action.strip():
        raise ValueError("请填写理由和处置方式 / Reason and disposition required.")
    data = dict(
        version=version,
        issue=issue["id"],
        rule=issue["rule"],
        severity=issue["severity"],
        decision=decision,
        reason=reason,
        remediation=action,
        verification=evidence,
        resolved=bool(evidence.strip()) and decision != "insufficient",
    )
    store.append("quality_review", uid, data, actor, rev)


def render():
    mode = st.radio(
        bi("Audit source", "审计来源"),
        ["historical", "injected"],
        format_func={
            "historical": bi("Historical orders", "历史订单"),
            "injected": bi("Synthetic injected defects", "合成缺陷注入"),
        }.get,
        horizontal=True,
    )
    store = ledger("quality-" + mode)
    actor = reviewer()
    if st.button(bi("Run the 18 rules and save snapshot", "重跑 18 项规则并保存快照")):
        if not actor.strip():
            st.error(bi("Enter a local alias.", "请先在侧栏填写代号。"))
        else:
            try:
                report = generate(ROOT / "data/raw", demo=mode == "injected")
                # A rerun with identical input and rules reuses its evidence version.
                if report["version"] not in recent(store, "audit"):
                    store.append("audit", report["version"], report, actor)
                st.success(bi("Audit completed.", "规则运行完成。"))
            except (OSError, ValueError) as exc:
                st.error(str(exc))
    audits = recent(store, "audit")
    if not audits:
        st.info(
            bi(
                "No saved audit for this source. Run the checks above.",
                "此来源尚无审计快照，可点击上方按钮生成。",
            )
        )
        return
    version = st.selectbox(
        bi("Evidence version", "证据版本"),
        list(reversed(audits)),
        format_func=lambda s: s[:16],
    )
    data = audits[version]["data"]
    reviews = recent(store, "quality_review")
    issues = [
        dict(
            i,
            state="resolved"
            if reviews.get(version + "/" + i["id"], {}).get("data", {}).get("resolved")
            else "open",
        )
        for i in data["issues"]
    ]
    delivery = data["delivery"]
    st.caption(bi("Snapshot source hash", "来源快照哈希") + " " + data["source"][:16])
    a, b, c = st.columns(3)
    a.metric(
        bi("Distinct affected orders", "涉及订单数"),
        len({i["order_ref"] for i in issues if i["order_ref"]}),
    )
    b.metric(
        bi("Critical open findings", "待处理严重异常"),
        sum(i["severity"] == "critical" and i["state"] == "open" for i in issues),
    )
    c.metric(
        bi("Delivery-date coverage", "已签收订单日期覆盖"),
        f"{delivery['eligible']:,}/{delivery['delivered']:,}",
    )
    with st.expander(
        bi("Rule matrix and eligibility reconciliation", "规则矩阵与口径核对"),
        expanded=True,
    ):
        st.dataframe(data["matrix"], hide_index=True)
        comparable = [
            v
            for v, r in audits.items()
            if v != version and r["data"]["source"] == data["source"]
        ]
        if comparable:
            prior = st.selectbox(
                bi("Prior rule version on identical source", "同源数据的历史规则版本"),
                comparable,
                format_func=lambda v: v[:16],
            )
            old = {r["rule"]: r for r in audits[prior]["data"]["matrix"]}
            st.dataframe(
                [
                    dict(
                        rule=r["rule"],
                        before_n=old[r["rule"]]["checked"],
                        after_n=r["checked"],
                        before_flagged=old[r["rule"]]["flagged"],
                        after_flagged=r["flagged"],
                    )
                    for r in data["matrix"]
                    if r["rule"] in old
                ],
                hide_index=True,
            )
            st.write(
                {
                    "before_delivery": audits[prior]["data"]["delivery"],
                    "after_delivery": delivery,
                }
            )
        diagnostic = (
            100 * delivery["late"] / delivery["delivered"]
            if delivery["delivered"]
            else None
        )
        valid = (
            100 * delivery["late"] / delivery["eligible"]
            if delivery["eligible"]
            else None
        )
        st.write(
            dict(
                late=delivery["late"],
                excluded=delivery["delivered"] - delivery["eligible"],
                diagnostic_all_delivered_pct=diagnostic,
                valid_dates_pct=valid,
                delta_pp=valid - diagnostic
                if valid is not None and diagnostic is not None
                else None,
            )
        )
        st.caption(
            bi(
                "Diagnostic includes delivered orders with unknown dates in the denominator. Source values are preserved. Review decisions do not automatically repair data.",
                "诊断列把未知日期的已签收订单也放入分母。审核结论只作记录，不会自动改写源数据。",
            )
        )
    rule = st.selectbox(
        bi("Filter rule", "筛选规则"), ["All"] + sorted({i["rule"] for i in issues})
    )
    severity = st.selectbox(
        bi("Severity", "严重度"), ["All", "critical", "high", "medium"]
    )
    status = st.selectbox(bi("Issue status", "问题状态"), ["All", "open", "resolved"])
    filtered = [
        i
        for i in issues
        if rule in ("All", i["rule"])
        and severity in ("All", i["severity"])
        and status in ("All", i["state"])
    ]
    if not filtered:
        st.info(bi("No matching findings.", "没有符合筛选条件的异常。"))
        return
    issue = st.selectbox(
        bi("Inspect masked finding", "检查脱敏异常"),
        filtered,
        format_func=lambda i: i["rule"] + " · " + i["ref"],
    )
    st.json(issue)
    st.caption(
        bi(
            "Check the masked observation against the rule and its KPI before classifying it.",
            "请对照观测值、规则预期及关联指标，再判定数据缺陷或合理例外。",
        )
    )
    uid = version + "/" + issue["id"]
    old = reviews.get(uid, {"revision": 0, "data": {}})
    if old["data"]:
        st.json(old["data"])
        with st.expander(bi("Review history", "审核修订历史")):
            st.dataframe(
                [
                    dict(
                        revision=r["revision"],
                        actor=r["actor"],
                        utc=r["created"],
                        **r["data"],
                    )
                    for r in store.entries("quality_review", False)
                    if r["id"] == uid
                ],
                hide_index=True,
            )
    with st.form("quality/" + uid + "/" + str(old["revision"])):
        decision = st.selectbox(
            bi("Disposition", "判定"),
            ["confirmed", "exception", "false positive", "insufficient"],
        )
        reason = st.text_area(bi("Reason and affected KPI", "理由及影响指标"))
        action = st.selectbox(
            bi("Remediation", "处置方式"),
            [
                "adjust rule",
                "quarantine",
                "correct transformation",
                "request clarification",
                "accept exception",
            ],
        )
        evidence = st.text_input(
            bi("Verification reference to resolve", "结案所需验证证据")
        )
        if st.form_submit_button(bi("Submit review", "提交审核")):
            submit(
                save_review,
                store,
                uid,
                version,
                issue,
                decision,
                reason,
                action,
                evidence,
                actor,
                old["revision"],
            )
