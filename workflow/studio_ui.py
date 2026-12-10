import streamlit as st
from workflow.benchmark import annotate, cases, freeze, POLICY, sample
from workflow.language import bi
from workflow.ledger import fingerprint
from workflow.service import INTENTS, GUIDANCE
from workflow.workspaces import ledger, reviewer, recent, submit, json_download


def annotation(store, actor, pop):
    seed = st.number_input(bi("Sampling seed", "抽样种子"), 0, 99999, 42)
    keys = sample(pop, seed)
    revisions = recent(store, "annotation")
    passno = st.radio(bi("Blind pass", "盲审轮次"), [1, 2], horizontal=True)
    first = [
        k
        for k in keys
        if revisions.get(k + "/1", {}).get("data", {}).get("state") == "submitted"
    ]
    if passno == 2:
        keys = first
    finished = sum(
        revisions.get(k + "/" + str(passno), {}).get("data", {}).get("state")
        == "submitted"
        for k in keys
    )
    st.caption(
        bi("Submitted / eligible", "已提交 / 可审核")
        + f" {finished}/{len(keys)} · "
        + POLICY
    )
    if not keys:
        st.info(bi("No eligible cases yet.", "此轮暂时没有可审案例。"))
        return
    key = st.selectbox(bi("Synthetic case", "合成工单"), keys)
    c = pop[key]
    ref = key + "/" + str(passno)
    old = revisions.get(ref, {"revision": 0})
    st.write(c["text"])
    st.json(
        dict(
            order_ref=c["order_id"],
            fulfillment=c["status"],
            as_of=bi("unavailable in V1", "V1 未提供时间戳"),
            policy=POLICY,
        )
    )
    if st.checkbox(
        bi("Reveal template label (assisted review)", "显示模板标签（辅助复核）"),
        key="reveal_" + ref,
    ):
        st.session_state["seen_" + ref] = True
        st.write(c["intent"], c["action"])
    previous = {}
    if old["revision"] and st.checkbox(
        bi("Load saved revision for editing", "载入已保存版本继续编辑"),
        key="edit_" + ref,
    ):
        st.session_state["seen_" + ref] = True
        previous = old["data"]
        st.caption(
            bi(
                "Editing an existing revision is an assisted pass.",
                "编辑已有版本计为辅助复核。",
            )
        )

    def selected(options, field):
        return (
            options.index(previous[field]) if previous.get(field) in options else None
        )

    with st.form("annotate/" + ref + "/" + str(old["revision"])):
        intent = st.selectbox(
            bi("Primary intent", "主要意图"), INTENTS, index=selected(INTENTS, "intent")
        )
        action = st.selectbox(
            bi("Expected next action", "预期处理动作"),
            list(GUIDANCE),
            index=selected(list(GUIDANCE), "action"),
        )
        review = st.radio(
            bi("Requires human review?", "需要人工介入？"),
            [True, False],
            index=selected([True, False], "review"),
        )
        family = st.text_input(
            bi("Template family for split isolation", "模板族（用于隔离数据集）"),
            previous.get("family", ""),
        )
        evidence = st.text_input(
            bi("Supporting facts or policy", "事实或政策证据"),
            previous.get("evidence", ""),
        )
        required_facts = st.multiselect(
            bi("Required response facts", "输出中必须核实的字段"),
            ["order_id", "status"],
            default=previous.get("required_facts", []),
        )
        reason = st.text_area(
            bi("Reason / ambiguity / skip reason", "理由、歧义或跳过原因"),
            previous.get("reason", ""),
        )
        tags = st.text_input(bi("Scenario tags", "场景标签"), previous.get("tags", ""))
        state = st.selectbox(
            bi("Save as", "保存类型"), ["draft", "submitted", "ambiguous", "skipped"]
        )
        if st.form_submit_button(bi("Save annotation revision", "保存标注修订")):
            values = {
                "pass": passno,
                "state": state,
                "intent": intent,
                "action": action,
                "review": review,
                "family": family,
                "evidence": evidence,
                "required_facts": required_facts,
                "reason": reason,
                "tags": tags,
                "seed": seed,
                "population": fingerprint(pop),
                "blind": not st.session_state.get("seen_" + ref, False),
            }
            submit(annotate, store, c, values, actor, old["revision"])
    pairs = [
        (revisions[k + "/1"]["data"], revisions[k + "/2"]["data"])
        for k in first
        if revisions.get(k + "/2", {}).get("data", {}).get("state") == "submitted"
    ]
    if pairs:
        st.write(
            {
                "second_pass_cases": len(pairs),
                "label_or_routing_changes": sum(
                    any(a[f] != b[f] for f in ("intent", "action", "review"))
                    for a, b in pairs
                ),
            }
        )
    st.caption(
        bi(
            "Second-pass agreement measures self-review consistency when the same person labels twice.",
            "同一人进行两轮盲审时，结果只代表自我复核一致性。",
        )
    )


def prediction(store, actor):
    runs = recent(store, "run")
    if not runs:
        st.info(
            bi(
                "Prediction reviews unlock after a frozen run.",
                "需先冻结人工评测集并产生运行结果。",
            )
        )
        return
    completed = store.entries("prediction_review")
    st.caption(
        bi("Completed / eligible outputs", "已复核 / 可复核输出")
        + f" {len(completed)}/{sum(len(r['data']['rows']) for r in runs.values())}"
    )
    if completed:
        st.write(
            bi("Correction rate in reviewed sample", "已审核样本的修正率"),
            sum(r["data"]["decision"] == "correct" for r in completed) / len(completed),
        )
    tasks = []
    for key, r in runs.items():
        for row in r["data"]["rows"]:
            tasks.append((fingerprint([key, row["case_id"]])[:16], key, row))
    tasks.sort()
    token, run, row = st.selectbox(
        bi("Blinded prediction", "匿名预测"), tasks, format_func=lambda item: item[0]
    )
    snapshot = runs[run]["data"]["manifest"]
    manifest = recent(store, "freeze")[snapshot]["data"]
    case = next(c for c in manifest["cases"] if c["case_id"] == row["case_id"])
    st.write(case["text"])
    st.json(
        {
            k: row[k]
            for k in (
                "expected",
                "expected_action",
                "gold_review",
                "raw",
                "guarded",
                "error",
            )
        }
    )
    old = recent(store, "prediction_review").get(token, {"revision": 0})
    with st.form("prediction/" + token + "/" + str(old["revision"])):
        choice = st.selectbox(
            bi("Decision", "审核判断"), ["accept", "correct", "escalate"]
        )
        rubric = {
            k: st.select_slider(k, [0, 1, 2], value=1)
            for k in ("factuality", "relevance", "clarity", "actionability")
        }
        category = st.selectbox(
            bi("Primary error", "主要错误"),
            ["none", "intent", "action", "routing", "evidence", "clarity", "other"],
        )
        reason = st.text_area(bi("Reason, correction and evidence", "理由、修正和证据"))
        if st.form_submit_button(bi("Submit prediction review", "提交输出审核")):
            if not reason.strip() and (min(rubric.values()) < 2 or choice != "accept"):
                st.error(
                    bi(
                        "Explain the correction or reduced score.",
                        "请说明修正或扣分原因。",
                    )
                )
            else:
                submit(
                    store.append,
                    "prediction_review",
                    token,
                    dict(
                        run=run,
                        case_id=row["case_id"],
                        decision=choice,
                        rubric=rubric,
                        category=category,
                        reason=reason,
                        active_seconds=None,
                    ),
                    actor,
                    old["revision"],
                )


def render():
    store = ledger("synthetic-benchmark")
    actor = reviewer()
    a, b, c = st.tabs(
        [
            bi("Benchmark annotation", "基准标注"),
            bi("Freeze and criteria", "冻结与验收标准"),
            bi("Prediction review", "预测输出复核"),
        ]
    )
    pop = cases()
    with a:
        annotation(store, actor, pop)
    with b:
        st.caption(
            bi(
                "Freeze submitted human revisions only. Previously exposed test cases and related families become regression cases.",
                "仅冻结已提交的人工修订；旧测试案例及其关联模板族进入回归集。",
            )
        )
        with st.form("freeze_manifest"):
            joint = st.slider(
                bi("Minimum joint success", "最低联合成功率"), 0.0, 1.0, 0.80
            )
            recall = st.slider(
                bi("Minimum review recall", "最低审核召回率"), 0.0, 1.0, 0.95
            )
            error = st.slider(
                bi("Maximum auto error", "最高自动处理错误率"), 0.0, 1.0, 0.05
            )
            support = st.number_input(
                bi("Minimum denominator per safety metric", "每项安全指标最小分母"),
                1,
                10000,
                20,
            )
            if st.form_submit_button(bi("Freeze reviewed benchmark", "冻结人工评测集")):
                submit(
                    freeze,
                    store,
                    pop,
                    actor,
                    dict(
                        min_joint=joint,
                        min_recall=recall,
                        max_auto_error=error,
                        min_support=support,
                    ),
                )
        for v in store.entries("freeze"):
            json_download(
                bi("Download frozen manifest ", "下载冻结清单 ") + v["id"][:12],
                v["data"],
                v["id"] + ".json",
            )
    with c:
        prediction(store, actor)
