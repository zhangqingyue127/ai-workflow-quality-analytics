"""Translate presentation labels; keep stored data, user text and filter keys stable."""

import json
from pathlib import Path

import pandas as pd
import streamlit as st

ZH = json.loads(Path(__file__).with_name("zh.json").read_text(encoding="utf-8"))


def chinese():
    return not st.session_state.get("english", False)


def formatter():
    mapping = ZH if chinese() else {}
    return lambda label: mapping.get(label, label)


def tr(label):
    return ZH.get(label, label) if chinese() else label


def bi(en, zh):
    return zh if chinese() else en


def display_frame(value):
    if not chinese():
        return value
    if isinstance(value, pd.Series):
        return value.rename(tr(value.name)).rename(index=tr)
    frame = pd.DataFrame(value).copy()
    for col in (
        "status",
        "order_status",
        "delay",
        "cohort",
        "model",
        "action",
        "intent",
        "expected",
        "segment",
    ):
        if col in frame:
            frame[col] = frame[col].map(tr)
    return frame.rename(columns=tr, index=tr).rename_axis(tr(frame.index.name))
