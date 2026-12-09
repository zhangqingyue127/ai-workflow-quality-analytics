from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest


@pytest.mark.parametrize("page", ["订单概览", "物流与评价", "数据质量", "模型评测", "错误分析", "人工审核模拟"])
def test_page(page):
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "dashboard.py"), default_timeout=30)
    app.run()
    app.sidebar.radio[0].set_value(page).run()
    assert not app.exception
    assert app.title[0].value == page
    if page == "订单概览" and app.sidebar.selectbox:
        app.sidebar.selectbox[0].select("SP").run()
        assert not app.exception
        assert app.metric[0].value != "0"
    if page == "人工审核模拟":
        app.number_input[0].set_value(500).run()
        assert not app.exception
        assert len(app.metric) == 2
