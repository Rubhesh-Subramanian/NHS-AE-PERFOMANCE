import numpy as np
import pandas as pd
import pytest

from nhs_ae.load import find_columns, load_folder, parse_period
from nhs_ae.metrics import funnel, most_improved, national_series
from nhs_ae.report import main as report_main

HEADER = ["Period", "Org Code", "Parent Org", "Org name", "A&E attendances Type 1", "A&E attendances Type 2",
          "Attendances over 4hrs Type 1", "Attendances over 4hrs Type 2",
          "Patients who have waited 4-12 hs from DTA to admission"]


def write_month(folder, month: pd.Timestamp, trusts, rng, header=HEADER):
    rows = []
    for code, name, size, rate in trusts:
        att = int(rng.normal(size, size * 0.05))
        over = int(att * (1 - rate) + rng.normal(0, att * 0.01))
        rows.append([f"MSitAE-{month:%B-%Y}".upper(), code, "REGION", name, att, 0, max(over, 0), 0, 5])
    rows.append([f"MSitAE-{month:%B-%Y}".upper(), "TOTAL", "", "England", 0, 0, 0, 0, 0])  # national row
    df = pd.DataFrame(rows, columns=header)
    df.to_csv(folder / f"monthly-ae-{month:%Y-%m}.csv", index=False)


TRUSTS = [
    ("RAA", "Big Average Trust", 20000, 0.72),
    ("RBB", "Big Poor Trust", 20000, 0.55),
    ("RCC", "Big Good Trust", 18000, 0.88),
    ("RDD", "Small Noisy Trust", 1500, 0.66),
    ("REE", "Medium Trust", 8000, 0.73),
]


@pytest.fixture
def folder(tmp_path):
    rng = np.random.default_rng(0)
    for m in pd.date_range("2025-01-01", "2026-06-01", freq="MS"):
        write_month(tmp_path, m, TRUSTS, rng)
    return tmp_path


def test_column_detection_handles_naming_variants():
    cols = find_columns(["Org Code", "Org Name", "Parent Org", "A&E Attendances - Type 1",
                         "Attendances Over 4 Hours - Type 1", "Emergency Admissions via A&E - Type 1"])
    assert cols["attendances_t1"] == "A&E Attendances - Type 1"
    assert cols["over_4h_t1"] == "Attendances Over 4 Hours - Type 1"


def test_missing_column_error_lists_columns():
    with pytest.raises(KeyError, match="Columns in file"):
        find_columns(["Org Code", "Org name"])


@pytest.mark.parametrize("text, expected", [
    ("MSitAE-JUNE-2026", "2026-06-01"), ("Monthly-AE-Jun-26", "2026-06-01"), ("ae_2025-11", "2025-11-01"),
])
def test_parse_period(text, expected):
    assert parse_period(text) == pd.Timestamp(expected)


def test_load_drops_total_row_and_reads_all_months(folder):
    df = load_folder(folder)
    assert "TOTAL" not in set(df["org_code"])
    assert df["month"].nunique() == 18
    assert set(df["org_code"]) == {t[0] for t in TRUSTS}


def test_national_series_is_attendance_weighted(folder):
    s = national_series(load_folder(folder))
    weighted = sum(size * rate for _, _, size, rate in TRUSTS) / sum(size for _, _, size, _ in TRUSTS)
    assert abs(s["pct_within_4h"].mean() - weighted) < 0.01


def test_funnel_flags_true_outliers_not_small_noisy_trust(folder):
    f = funnel(load_folder(folder)).set_index("org_code")
    assert f.loc["RBB", "status"] == "below (99.8%)"
    assert f.loc["RCC", "status"] == "above (99.8%)"
    # Limits are wider for the small trust than for a big one
    assert (f.loc["RDD", "upper_95"] - f.loc["RDD", "lower_95"]) > (f.loc["RAA", "upper_95"] - f.loc["RAA", "lower_95"])


def test_most_improved_detects_change(tmp_path):
    rng = np.random.default_rng(1)
    for m in pd.date_range("2025-01-01", "2026-06-01", freq="MS"):
        improving = 0.60 if m < pd.Timestamp("2025-12-01") else 0.80
        write_month(tmp_path, m, [("RXX", "Improver", 10000, improving), ("RYY", "Steady", 10000, 0.70)], rng)
    top = most_improved(load_folder(tmp_path)).iloc[0]
    assert top["org_name"] == "Improver" and top["change_pts"] > 15


def test_report_writes_outputs(folder, tmp_path, monkeypatch):
    out = tmp_path / "out"
    monkeypatch.setattr("sys.argv", ["report", str(folder), "--out", str(out)])
    report_main()
    assert (out / "national_trend.png").exists() and (out / "funnel.png").exists()
    text = (out / "findings.md").read_text()
    assert "Big Poor Trust" in text and "June 2026" in text
