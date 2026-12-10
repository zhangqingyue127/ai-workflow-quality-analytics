# M10–M13 操作与证据指南

打开看板后，左侧选择工作台。界面默认中文，可用左侧的 English 开关切换语言。调查草稿与人工操作记录保存在本机，克隆仓库后可用合成数据体验流程。

| 阶段 | 入口 | 可以验证的内容 |
| --- | --- | --- |
| M10 | 数据质量 | 运行 18 条规则，按规则查看脱敏订单、证据与指标分母。选择历史或注入数据，写入处置理由，重开页面查看记录。 |
| M11 | 标注与复核 | 选择工单，提交意图、动作、转人工判断和证据。可以独立做第二遍复核，再冻结指定版本。冻结清单保存当时的标签、数据划分与门槛。 |
| M12 | 模型评测、质量保证 | 先查看存档的 V1 对比。对已冻结的 V2 清单运行本地评测后，可比较相同案例的结果、路由错误和耗时。确认缺陷后记录处理过程，关闭时需关联通过的测试与验证证据。 |
| M13 | 质量保证与行动 | 将调查、质量处置或评测发现关联到行动，填写负责人、优先级和验收依据。输入业务量及各环节耗时可估算工作量，导出证据包并记录发布意见。 |

历史快照共 96,478 笔已送达订单，其中 96,470 笔符合延迟率口径，6,534 笔延迟。18 条规则产生 311 条候选异常，涉及 311 笔订单。人工认定缺陷数需查看处置记录。注入样本中的两条告警来自同一笔合成订单。三个 H1 调查草稿留在原本机调查库。

### Reproduce the workflow

Start Streamlit as described in the README. The business workspace reads a local DuckDB warehouse. The other workspaces use versioned SQLite events under `artifacts/`. Neither database needs a network port. Raw order data, local investigation text and operational records stay on the machine. Use the quality workspace to generate a snapshot from the available source.

The studio starts with 150 synthetic cases. Only explicitly submitted annotations enter a frozen manifest. Cases connected by order or template family stay together, and families exposed in the V1 test split are assigned to regression. The archived V1 comparison covers 45 synthetic test cases. No V2 accuracy or business savings can be inferred from the queue size.

After creating a frozen manifest locally, substitute its ID and the operator's name in the command below. Use the application environment for rules. The basic and candidate variants require the model environment and local FLAN weights described in the runbook. Run on development data first. The locked split permits one attempt per frozen version and variant.

```powershell
.\.venv\Scripts\python.exe -m workflow.release <manifest-id> dev rules --actor <operator>
.\.venv\Scripts\python.exe -m workflow.test_receipt
```

The QA explorer reads the latest pytest receipt under `docs/qa/`. Integration fixtures exercise review, freeze and defect closure in temporary databases. Manual QA, human label approval, blind output review and the final business and release signoffs require separately recorded human evidence. Workload estimates use the scenario inputs supplied by the operator. Measured production time savings require observed handling times.
