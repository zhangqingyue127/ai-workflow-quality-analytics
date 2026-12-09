import json
from pathlib import Path

import duckdb
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent
DB = ROOT / "artifacts/olist.duckdb"
PAGES = ["订单概览", "物流与评价", "数据质量", "模型评测", "错误分析", "人工审核模拟"]
st.set_page_config(page_title="电商售后分析", layout="wide")
page = st.sidebar.radio("分析页面", PAGES)
st.title(page)

if page in PAGES[:2]:
    if not DB.exists():
        st.info("请先按 README 构建 DuckDB 订单库。")
        st.stop()
    with duckdb.connect(str(DB), read_only=True) as db:
        states = db.sql("SELECT DISTINCT state FROM order_facts ORDER BY state").fetchall()
        state = st.sidebar.selectbox("客户所在州", ["全部"] + [s for s, in states if s])
        sql_filter = " WHERE (? = '全部' OR state = ?) "
        if page == PAGES[0]:
            monthly = db.execute("""
                SELECT date_trunc('month', purchased) AS month, count(*) AS orders,
                       sum(paid)::DOUBLE AS recorded_payments_brl
                FROM order_facts """ + sql_filter + " GROUP BY month ORDER BY month",
                [state, state]).df()
            st.metric("订单数", f"{monthly.orders.sum():,}")
            st.bar_chart(monthly, x="month", y="orders")
            st.dataframe(monthly, hide_index=True)
            st.caption("按下单月份统计。金额为记录支付额，含运费，未扣退款。")
        else:
            result = db.execute("""
                SELECT CASE WHEN late THEN '延迟' ELSE '准时' END AS delivery,
                       count(*) AS orders, count(score) AS reviewed, avg(score) AS mean_score,
                       100*avg((score <= 2)::INT) AS low_score_pct
                FROM order_facts """ + sql_filter + " AND late IS NOT NULL GROUP BY late ORDER BY late",
                [state, state]).df()
            st.dataframe(result, hide_index=True)
            st.bar_chart(result, x="delivery", y="low_score_pct")
            st.caption("按签收日和承诺日比较。同一订单先平均评价，均分不超过 2 即为低分。")
elif page == PAGES[2]:
    st.markdown((ROOT / "docs/quality.md").read_text(encoding="utf-8"))
else:
    runs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((ROOT / "docs/evaluation").glob("*.json"))]
    if not runs:
        st.info("请先运行测试集评测。")
        st.stop()
    if page == PAGES[3]:
        comparison = pd.DataFrame([dict(model=r["mode"], **{k:v for k,v in r["summary"].items() if k != "errors"}) for r in runs])
        st.dataframe(comparison, hide_index=True)
        st.bar_chart(comparison, x="model", y=["accuracy", "macro_f1"])
        st.caption("同一组合成测试工单。订单号和状态由程序从输入复制。")
    else:
        run = st.selectbox("评测方法", [r["mode"] for r in runs])
        rows = pd.DataFrame(next(r["rows"] for r in runs if r["mode"] == run))
        if page == PAGES[4]:
            cases = pd.read_json(ROOT / "data/evaluation/cases.jsonl", lines=True)
            errors = rows.loc[rows.expected != rows.intent].merge(cases[["case_id", "text"]], on="case_id")
            st.metric("意图分类错误", len(errors))
            st.dataframe(errors[["case_id","text","expected","intent","action"]], hide_index=True)
        else:
            volume = st.number_input("假设每日工单数", 1, 100000, 1000)
            minutes = st.number_input("假设每单审核分钟", 0.1, 120.0, 4.0)
            rate = rows.needs_review.mean()
            automatic = rows[~rows.needs_review]
            st.metric("预计每日人工审核时数", f"{volume * rate * minutes / 60:.1f}")
            st.metric("预计每日节省审核时数", f"{volume * (1-rate) * minutes / 60:.1f}")
            st.write(f"测试集自动分流 {len(automatic)} 单，其中意图预测错误 {sum(automatic.expected != automatic.intent)} 单。")
            st.caption("仅模拟人工工时，假设线上意图分布与测试集一致，并忽略返工及模型成本。")
