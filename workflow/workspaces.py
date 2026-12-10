"""Shared local form and evidence controls for the operations workspaces."""

import json
from pathlib import Path
import streamlit as st
from workflow.language import bi
from workflow.ledger import Ledger

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "artifacts"
DB = ART / "operations.sqlite"


def ledger(mode):
    return Ledger(DB, mode)


def reviewer():
    return st.sidebar.text_input(
        bi("Local reviewer alias", "本地审核人代号"),
        key="actor",
        placeholder="analyst-01",
    )


def recent(store, kind):
    return {r["id"]: r for r in store.entries(kind)}


def submit(fn, *args):
    try:
        fn(*args)
    except (ValueError, KeyError) as exc:
        st.error(str(exc))
    else:
        st.session_state["operations_notice"] = bi("Saved locally.", "已保存到本地。")
        st.rerun()


def json_download(title, value, name):
    st.download_button(
        title, json.dumps(value, ensure_ascii=False, indent=2), name, "application/json"
    )


def require(values, *names):
    if any(not str(values.get(k, "")).strip() for k in names):
        raise ValueError("Required fields / 必填项: " + ", ".join(names))
