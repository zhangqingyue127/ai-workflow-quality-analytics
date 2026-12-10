from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from workflow.language import ZH

PAGES = [
    "Executive Overview",
    "Business Analytics",
    "Data Quality",
    "Model Evaluation",
    "Error Analysis",
    "Review Workload",
]


@pytest.mark.parametrize("page", PAGES)
def test_page(page):
    app = AppTest.from_file(
        str(Path(__file__).resolve().parents[1] / "dashboard.py"), default_timeout=40
    )
    app.run()
    assert not app.sidebar.toggle[0].value
    app.sidebar.radio[0].set_value(page).run()
    assert not app.exception
    assert app.title[0].value == ZH[page]
    app.sidebar.toggle[0].set_value(True).run()
    assert not app.exception
    assert app.title[0].value == page
    if page == "Review Workload":
        app.number_input[0].set_value(500).run()
        assert not app.exception
        assert len(app.metric) == 2
    if page == "Business Analytics":
        app.sidebar.button[0].click().run()
        assert not app.exception
        assert app.session_state.workbench_visit == 1
        assert any(w.label == "Save investigation" for w in app.button)
