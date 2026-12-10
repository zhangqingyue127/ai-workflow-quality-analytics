import json
from pathlib import Path

import pandas as pd
import streamlit as st

from workflow.business_ui import render
from workflow.language import formatter, bi, chinese, display_frame, tr

ROOT = Path(__file__).resolve().parent
DB = ROOT / "artifacts/olist.duckdb"
PAGES = [
    "Executive Overview",
    "Business Analytics",
    "Data Quality",
    "Model Evaluation",
    "Review Studio",
    "QA and Actions",
]

st.set_page_config(page_title="经营分析 · Business Analytics", layout="wide")
st.sidebar.toggle("English / 英文", value=False, key="english")


def open_workbench():
    st.session_state.workspace = "Business Analytics"
    st.session_state.workbench_visit = st.session_state.get("workbench_visit", 0) + 1


st.sidebar.button(
    bi("Open investigation workbench", "打开调查工作台"), on_click=open_workbench
)
page = st.sidebar.radio(
    tr("Workspace"), PAGES, key="workspace", format_func=formatter()
)
st.title(tr(page))


def archived_quality():
    report = (ROOT / "docs/quality.md").read_text(encoding="utf-8")
    if chinese():
        from workflow.quality import LABELS

        checks = [
            "客户主键完整且唯一",
            "订单主键完整且唯一",
            "商品明细组合主键完整且唯一",
            "支付明细组合主键完整且唯一",
            "评价组合主键完整且唯一",
            "订单关联到有效客户",
            "商品明细关联到有效订单",
            "支付关联到有效订单",
            "评价关联到有效订单",
            "订单状态有效",
            "下单时间有效",
            "签收时间有效且已签收订单有签收时间",
            "签收不早于下单",
            "评分为 1 至 5 的整数",
            "商品金额非负",
            "运费非负",
            "支付金额非负",
            "商品加运费与支付金额差异不超过 0.01 雷亚尔",
        ]
        for label, translated in zip(LABELS, checks, strict=True):
            report = report.replace(label, translated)
        report = report.replace(
            "# Data quality audit — raw", "# 原始订单数据质量报告"
        ).replace(
            "| Rule | Check | Checked | Flagged | Flagged % | Example keys (up to 3) |",
            "| 规则 | 检查内容 | 检查数 | 异常数 | 异常比例（%） | 示例记录（最多 3 条） |",
        )
    st.markdown(report)


def archived_evaluation(section):
    runs = [
        json.loads(p.read_text(encoding="utf-8"))
        for p in sorted((ROOT / "docs/evaluation").glob("*.json"))
    ]
    if not runs:
        st.info(bi("Run the test-set evaluation first.", "请先运行测试集评测。"))
        st.stop()
    if section == "Model Evaluation":
        comparison = display_frame(
            pd.DataFrame(
                [
                    dict(
                        model=r["mode"],
                        **{k: v for k, v in r["summary"].items() if k != "errors"},
                    )
                    for r in runs
                ]
            )
        )
        st.dataframe(comparison, hide_index=True)
        st.bar_chart(comparison, x=tr("model"), y=[tr("accuracy"), tr("macro_f1")])
        st.caption(
            bi(
                "All variants use the same synthetic tickets. Order ID and status are copied from the input.",
                "各方法使用同一组合成工单。订单号和状态从输入复制。",
            )
        )
    else:
        run = st.selectbox(
            bi("Evaluation method", "评测方法"),
            [r["mode"] for r in runs],
            format_func=formatter(),
            key="evaluation_method",
        )
        rows = pd.DataFrame(next(r["rows"] for r in runs if r["mode"] == run))
        if section == "Error Analysis":
            cases = pd.read_json(ROOT / "data/evaluation/cases.jsonl", lines=True)
            errors = rows.loc[rows.expected != rows.intent].merge(
                cases[["case_id", "text"]], on="case_id"
            )
            st.metric(
                bi("Incorrect intent classifications", "意图分类错误"), len(errors)
            )
            st.dataframe(
                display_frame(
                    errors[["case_id", "text", "expected", "intent", "action"]]
                ),
                hide_index=True,
            )
        else:
            volume = st.number_input(
                bi("Assumed daily ticket volume", "假设每日工单数"),
                1,
                100000,
                1000,
                key="sim_volume",
            )
            minutes = st.number_input(
                bi("Minutes per manual review", "假设每单审核分钟"),
                0.1,
                120.0,
                4.0,
                key="sim_minutes",
            )
            rate = rows.needs_review.mean()
            automatic = rows[~rows.needs_review]
            st.metric(
                bi("Projected daily review hours", "预计每日人工审核时数"),
                f"{volume * rate * minutes / 60:.1f}",
            )
            st.metric(
                bi("Projected daily hours saved", "预计每日节省审核时数"),
                f"{volume * (1 - rate) * minutes / 60:.1f}",
            )
            wrong = sum(automatic.expected != automatic.intent)
            st.write(
                bi(
                    f"{len(automatic)} test tickets routed automatically, including {wrong} intent errors.",
                    f"测试集自动分流 {len(automatic)} 单，其中意图预测错误 {wrong} 单。",
                )
            )
            st.caption(
                bi(
                    "Scenario assumes the test-set intent mix and excludes rework and model costs.",
                    "模拟假设线上意图分布与测试集一致，忽略返工及模型成本。",
                )
            )


if "operations_notice" in st.session_state:
    st.success(st.session_state.pop("operations_notice"))
if page in PAGES[:2]:
    render(page, DB)
elif page == "Data Quality":
    from workflow import quality_ui

    quality_ui.render()
    with st.expander(bi("Archived V1 audit", "V1 归档审计")):
        archived_quality()
elif page == "Review Studio":
    from workflow import studio_ui

    studio_ui.render()
elif page == "Model Evaluation":
    from workflow import release_ui

    section = st.radio(
        bi("Evaluation workspace", "评测内容"),
        ["V2", "Model Evaluation", "Error Analysis"],
        format_func=formatter(),
        horizontal=True,
    )
    if section == "V2":
        release_ui.render()
    else:
        archived_evaluation(section)
        if section == "Model Evaluation":
            release_ui.legacy(
                [
                    json.loads(p.read_text(encoding="utf-8"))
                    for p in sorted((ROOT / "docs/evaluation").glob("*.json"))
                ]
            )
else:
    from workflow import qa_ui

    qa_ui.render()
    with st.expander(bi("Archived V1 workload simulation", "V1 工时模拟")):
        archived_evaluation("Review Workload")
