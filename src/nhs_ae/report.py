"""Generate charts and a findings summary. Every number in the summary is computed, not typed.

    python -m nhs_ae.report data/raw --out reports/
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .load import load_folder
from .metrics import funnel, most_improved, national_series

# Reference line only. 78% has been used as an interim all-types standard in recent NHS planning
# guidance; check the current figure, and note it applies to all A&E types, not Type 1 alone.
TARGET = 0.78


def plot_national(series: pd.DataFrame, path: Path) -> None:
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.plot(series["month"], series["pct_within_4h"] * 100, color="#1f4e79", lw=1.5, label="Monthly")
    ax.plot(series["month"], series["rolling_12m"] * 100, color="#9aa5b1", lw=2, label="12-month average")
    ax.axhline(TARGET * 100, color="#c0392b", ls="--", lw=1, label=f"{TARGET:.0%} reference (all-types standard)")
    ax.set_ylabel("% seen within 4 hours (Type 1)")
    ax.set_title("England: Type 1 A&E four-hour performance")
    ax.legend(frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_funnel(f: pd.DataFrame, path: Path) -> None:
    fig, ax = plt.subplots(figsize=(9, 5))
    n = np.linspace(f["attendances"].min(), f["attendances"].max(), 300)
    p = f["national_rate"].iloc[0]
    for z, style in [(1.96, ":"), (3.09, "--")]:
        se = np.sqrt(p * (1 - p) / n)
        ax.plot(n, (p - z * se) * 100, "k" + style, lw=0.8)
        ax.plot(n, (p + z * se) * 100, "k" + style, lw=0.8)
    colours = f["status"].map(lambda s: "#c0392b" if s.startswith("below") else
                              "#1e8449" if s.startswith("above") else "#7f8c8d")
    ax.scatter(f["attendances"], f["pct_within_4h"] * 100, c=colours, s=18, alpha=0.8)
    ax.axhline(p * 100, color="k", lw=1)
    ax.set_xlabel("Type 1 attendances (last 3 months)")
    ax.set_ylabel("% within 4 hours")
    ax.set_title("Trusts vs national rate, with 95% (dotted) and 99.8% (dashed) limits")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def summary(df: pd.DataFrame, series: pd.DataFrame, f: pd.DataFrame, improved: pd.DataFrame) -> str:
    last = series.iloc[-1]
    year_ago = series[series["month"] == last["month"] - pd.DateOffset(months=12)]
    yoy = (f"{(last['pct_within_4h'] - year_ago['pct_within_4h'].iloc[0]) * 100:+.1f} points vs a year earlier"
           if not year_ago.empty else "no comparison month a year earlier")
    counts = f["status"].value_counts()
    below = f[f["status"] == "below (99.8%)"].head(5)
    lines = [
        f"# A&E four-hour performance: findings ({df['month'].min():%b %Y} to {last['month']:%b %Y})",
        "",
        (f"- **England, {last['month']:%B %Y}:** {last['pct_within_4h']:.1%} of Type 1 attendances were seen "
        f"within 4 hours ({yoy}). Reference line: {TARGET:.0%} (an all-types standard, so not directly comparable to Type 1)."),
        (f"- **Trusts compared (last 3 months):** {len(f)}. Below the 99.8% limit: {counts.get('below (99.8%)', 0)}; "
        f"above it: {counts.get('above (99.8%)', 0)}; within limits: {counts.get('within limits', 0)}."),
        "",
        "## Trusts furthest below expected (99.8% limit)",
        "",
        "| Trust | Attendances | % within 4h |",
        "|---|---|---|",
        *[f"| {r.org_name} | {r.attendances:,.0f} | {r.pct_within_4h:.1%} |" for r in below.itertuples()],
        "",
        "## Most improved (latest 3 months vs same period last year)",
        "",
        "| Trust | Change (points) |",
        "|---|---|",
        *[f"| {r.org_name} | {r.change_pts:+.1f} |" for r in improved.head(5).itertuples()],
        "",
        ("*Type 1 = major consultant-led emergency departments. Source: NHS England, Monthly A&E Attendances "
        "and Emergency Admissions.*"),
    ]
    return "\n".join(lines)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("data", type=Path)
    p.add_argument("--out", type=Path, default=Path("reports"))
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    df = load_folder(args.data)
    series, f, improved = national_series(df), funnel(df), most_improved(df)
    plot_national(series, args.out / "national_trend.png")
    plot_funnel(f, args.out / "funnel.png")
    f.to_csv(args.out / "trust_funnel.csv", index=False)
    (args.out / "findings.md").write_text(summary(df, series, f, improved), encoding="utf-8")
    print((args.out / "findings.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
