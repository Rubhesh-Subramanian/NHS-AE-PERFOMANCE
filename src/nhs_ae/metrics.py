"""Performance metrics and a funnel-plot comparison of trusts.

Why a funnel plot: ranking trusts in a league table treats a small trust's 85% the same as a
large trust's 85%, but small samples vary more by chance. A funnel plot draws control limits
that narrow as volume grows, and only flags trusts outside what chance alone would explain.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

Z_95, Z_998 = 1.96, 3.09  # two-sided 95% and 99.8% limits, standard in NHS funnel plots


def add_performance(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["within_4h"] = out["attendances"] - out["over_4h"]
    out["pct_within_4h"] = out["within_4h"] / out["attendances"]
    return out


def national_series(df: pd.DataFrame) -> pd.DataFrame:
    g = df.groupby("month")[["attendances", "over_4h"]].sum()
    g["pct_within_4h"] = 1 - g["over_4h"] / g["attendances"]
    g["rolling_12m"] = g["pct_within_4h"].rolling(12, min_periods=3).mean()
    return g.reset_index()


def funnel(df: pd.DataFrame, months: int = 3) -> pd.DataFrame:
    """Compare trusts over the most recent `months` months against the national rate."""
    recent = df[df["month"] >= df["month"].max() - pd.DateOffset(months=months - 1)]
    t = recent.groupby(["org_code", "org_name"])[["attendances", "over_4h"]].sum().reset_index()
    t["pct_within_4h"] = 1 - t["over_4h"] / t["attendances"]
    p = 1 - t["over_4h"].sum() / t["attendances"].sum()
    se = np.sqrt(p * (1 - p) / t["attendances"])
    for name, z in [("95", Z_95), ("998", Z_998)]:
        t[f"lower_{name}"] = p - z * se
        t[f"upper_{name}"] = p + z * se
    t["national_rate"] = p
    t["status"] = np.select(
        [t["pct_within_4h"] < t["lower_998"], t["pct_within_4h"] < t["lower_95"],
         t["pct_within_4h"] > t["upper_998"], t["pct_within_4h"] > t["upper_95"]],
        ["below (99.8%)", "below (95%)", "above (99.8%)", "above (95%)"],
        default="within limits",
    )
    return t.sort_values("pct_within_4h")


def most_improved(df: pd.DataFrame, months: int = 12, min_attendances: int = 3000) -> pd.DataFrame:
    """Change in 4-hour performance: latest 3 months vs the same 3 months a year earlier."""
    latest = df["month"].max()

    def window(end: pd.Timestamp) -> pd.DataFrame:
        w = df[(df["month"] > end - pd.DateOffset(months=3)) & (df["month"] <= end)]
        g = w.groupby(["org_code", "org_name"])[["attendances", "over_4h"]].sum()
        g = g[g["attendances"] >= min_attendances]
        return 1 - g["over_4h"] / g["attendances"]

    now, before = window(latest), window(latest - pd.DateOffset(months=months))
    change = (now - before).dropna().rename("change_pts").mul(100).round(1)
    return change.sort_values(ascending=False).reset_index()
