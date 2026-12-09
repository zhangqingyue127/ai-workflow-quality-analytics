from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest


@pytest.mark.parametrize("page", ["Executive Overview", "Business Analytics", "数据质量", "模型评测", "错误分析", "人工审核模拟"])
def test_page(page):
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "dashboard.py"), default_timeout=30)
    app.run()
    app.sidebar.radio[0].set_value(page).run()
    assert not app.exception
    assert app.title[0].value == page
    if page == "人工审核模拟":
        app.number_input[0].set_value(500).run()
        assert not app.exception
        assert len(app.metric) == 2
