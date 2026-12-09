"""M9 retrospective cohort metrics; all counts below are at order grain."""

from math import sqrt
import numpy as np
import pandas as pd

OUTCOMES = {
    "Late delivery": ("late_count", "delivery_n"),
    "Low review": ("low_count", "review_n"),
}
DIMENSIONS = {
    "State": "state",
    "Purchase month": "month",
    "Primary seller": "primary_seller",
}


def prepare(frame):
    df = frame.copy()
    df["purchased"] = pd.to_datetime(df.purchased)
    df["month"] = df.purchased.dt.strftime("%Y-%m")
    df["orders"] = 1
    df["delivery_n"] = df.delay_days.notna().astype(int)
    df["late_count"] = df.delay_days.gt(0).fillna(False).astype(int)
    df["review_n"] = df.rating.notna().astype(int)
    df["low_count"] = df.rating.le(2).fillna(False).astype(int)
    df["legacy_low"] = df.legacy_rating.le(2).fillna(False).astype(int)
    df["paid_n"] = df.paid.notna().astype(int)
    df["delay_band"] = pd.cut(
        df.delay_days.astype(float),
        [-np.inf, 0, 3, 7, np.inf],
        labels=["On time", "1–3 days", "4–7 days", "8+ days"],
    )
    for dim in DIMENSIONS.values():
        df[dim] = df[dim].fillna("(unknown)")
    return df


def scope(df, start, end, state):
    mask = df.purchased.between(pd.Timestamp(start), pd.Timestamp(end))
    if state != "All":
        mask &= df.state == state
    return df.loc[mask]


COUNTS = [
    "orders",
    "delivery_n",
    "late_count",
    "review_n",
    "low_count",
    "legacy_low",
    "paid_n",
]


def summary(df):
    result = df[COUNTS].sum().to_dict()
    result["paid_brl"] = df.paid.sum(min_count=1)
    return result


def percent(num, den):
    return 100 * num / den if den else float("nan")


def monthly(df, start, end):
    months = pd.period_range(start, end, freq="M").astype(str)
    grouped = df.groupby("month")[COUNTS].sum().reindex(months, fill_value=0)
    grouped["payments_brl"] = df.groupby("month").paid.sum(min_count=1)
    for name, (num, den) in OUTCOMES.items():
        grouped[name + " %"] = 100 * grouped[num] / grouped[den].replace(0, np.nan)
    grouped["Review coverage %"] = (
        100 * grouped.review_n / grouped.orders.replace(0, np.nan)
    )
    return grouped.rename_axis("month")


def wilson(k, n):
    if not n:
        return (float("nan"), float("nan"))
    p, z = k / n, 1.959963984540054
    scale = 1 + z * z / n
    center = (p + z * z / (2 * n)) / scale
    width = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / scale
    return (max(0, 100 * (center - width)), min(100, 100 * (center + width)))


def segments(current, reference, dim, outcome):
    num, den = OUTCOMES[outcome]

    def group(df, suffix):
        return (
            df.groupby(dim)[[num, den]]
            .sum()
            .rename(columns={num: "adverse" + suffix, den: "n" + suffix})
        )

    out = group(current, "1").join(group(reference, "0"), how="outer").fillna(0)
    comparable = bool(out.n0.sum() and out.n1.sum())
    for suffix in ("0", "1"):
        n = out["n" + suffix]
        out["rate" + suffix] = 100 * out["adverse" + suffix] / n.replace(0, np.nan)
        out["mix" + suffix] = n / n.sum() if n.sum() else np.nan
    both = (out.n0 > 0) & (out.n1 > 0)
    out["mix_pp"] = ((out.mix1 - out.mix0) * (out.rate1 + out.rate0) / 2).where(
        both, 0.0
    )
    out["within_pp"] = ((out.rate1 - out.rate0) * (out.mix1 + out.mix0) / 2).where(
        both, 0.0
    )
    out["entry_exit_pp"] = (
        out.mix1 * out.rate1.fillna(0) - out.mix0 * out.rate0.fillna(0)
    ).where(~both, 0.0)
    if not comparable:
        out[["mix_pp", "within_pp", "entry_exit_pp"]] = np.nan
    out["contribution_pp"] = out.mix_pp + out.within_pp + out.entry_exit_pp
    out["change_pp"] = out.rate1 - out.rate0
    out["low_support"] = (out.n0 < 30) | (out.n1 < 30)
    out = (
        out.rename_axis("segment")
        .reset_index()
        .sort_values(["adverse1", "segment"], ascending=[False, True])
    )
    out["cumulative_share_pct"] = (
        100 * out.adverse1.cumsum() / out.adverse1.sum()
        if out.adverse1.sum()
        else np.nan
    )
    return out
