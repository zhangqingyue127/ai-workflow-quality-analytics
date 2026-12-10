# AI Business Workflow V2 · 电商履约分析与售后 AI 评测

**[打开交互演示 · Open the live dashboard](https://zhangqingyue127.github.io/ai-workflow-quality-analytics/)**

在线展示页支持按下单月份和客户所在州筛选订单，查看延迟率、低分评价率和各州延迟订单量。完整的六个工作台可按下方说明在本机运行。

V2 用 DuckDB 和 SQL 分析巴西 Olist 订单，支持从履约指标下钻到州、卖家和脱敏订单。历史数据中，96,470 笔订单符合延迟率口径，其中 6,534 笔延迟。独立的合成售后工单用于模型评测。工程功能已交付至 M13，人工复核和发布签字仍待完成。

V2 combines order-level delivery analysis with data quality investigations and after-sales AI evaluation. The dashboard has six workspaces and supports Chinese and English. [V2 progress](docs/v2_progress.md) · [操作指南 / Operating guide](docs/v2_operations.md) · [Automated test results](docs/qa/latest.json)

看板默认中文。左侧 **English / 英文** 开关切换界面语言。要查看或保存调查，点击左侧 **打开调查工作台**，在 **打开已保存的调查** 中选择标题；填写后点击表单底部的 **保存调查**。切换语言前请先保存正在编辑的表单。

The dashboard starts in Chinese. Use the **English / 英文** switch in the sidebar, then **Open investigation workbench** to create or reopen a draft. Save your form before switching languages. Original ticket messages and analyst notes retain their authored language.


## Start the dashboard on Windows

M9 adds **Executive Overview** and **Business Analytics**. Use the [H1 investigation guide](docs/h1-investigations.md) to compare purchase cohorts, explore delivery and review metrics, and save analyst-authored evidence. The other four workspaces cover data quality, annotation and blind review, model release evaluation, and QA and action tracking. The [M10–M13 guide](docs/v2_operations.md) describes the available evidence and how to reproduce it.

The dashboard combines a DuckDB order analysis, an 18-rule quality audit and a three-way ticket-classification experiment. With the local raw CSVs and application dependencies in place:

```powershell
.\.venv\Scripts\python.exe -m workflow.analytics data/raw artifacts/olist.duckdb
.\.venv\Scripts\python.exe -m streamlit run dashboard.py --server.address 127.0.0.1
```

See the [runbook](docs/runbook.md) for installation, tests, API and model reproduction. Read the [business analysis](docs/business-analysis.md), [quality audit](docs/quality.md), [annotation guide](docs/annotation.md) and [model evaluation](docs/model-evaluation.md) for methods and results.

## Bootstrap and inventory

From the repository root, use Python 3.14 for the tested full application setup.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m workflow
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The inventory command uses the Python standard library. Run the full suite with `.\.venv\Scripts\python.exe -m pytest -q`.

## Data layout

- `data/synthetic/` holds a hand-built subset of Olist-style columns. Two fictional orders cover a delivered and reviewed order with multiple items and payment records, and a shipped order awaiting delivery.
- `data/raw/` holds local real data. Download the archive from [Olist on Kaggle](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) and extract its CSVs here. The analysis uses five source tables covering orders, customers, order items, payments and reviews. Git ignores raw data.
- `workflow/` holds Python code. `tests/` holds bootstrap checks. `docs/` holds milestone evidence and reusable templates.

## Milestones

The [V2 baseline audit](docs/v2_baseline_audit.md) records the source reconciliation and review-score sensitivity. See [V2 progress](docs/v2_progress.md) for executed checks and the current milestone status.

| V2 milestone | Delivered scope |
| --- | --- |
| M8 | Baseline audit and reconciliation of metric definitions |
| M9 | Executive overview, business analytics and saved investigations |
| M10 | Quality issue workbench, adjudication and audit history |
| M11 | Annotation, blind review and benchmark freezing |
| M12 | Versioned evaluation, regression checks and defect tracking |
| M13 | Action tracking, workload scenarios and release evidence |

### V1 foundation

| Milestone | Scope |
| --- | --- |
| M0 | Local setup, documentation, data preparation and smoke tests |
| M1 | Data quality rules and defect injection |
| M2 | DuckDB, SQL, logistics and review analysis |
| M3 | Intent labels, annotation guide and evaluation cases |
| M4 | Model integration and output validation |
| M5 | Comparative evaluation and error analysis |
| M6 | Streamlit dashboard and regression tests |
| M7 (optional) | API, review workflow, CI and deployment |

Implementation follows the visible [shared project brief](https://chatgpt.com/s/t_6b18def39a4c81918c90d41d998fdc96). The separate English specification linked in the brief could not be downloaded. See [progress](docs/progress.md) for milestone evidence and remaining external verification.
