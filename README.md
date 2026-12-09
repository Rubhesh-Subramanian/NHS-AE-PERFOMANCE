# NHS A&E Four-Hour Performance

![CI](https://github.com/USERNAME/nhs-ae-performance/actions/workflows/ci.yml/badge.svg)

**Question:** How is England's A&E four-hour performance changing, and which hospital trusts are genuinely performing worse or better than expected, rather than just looking bad because of chance?

**Stack:** Python · pandas · matplotlib · Streamlit · pytest · GitHub Actions
**Data:** [NHS England Monthly A&E Attendances and Emergency Admissions](https://www.england.nhs.uk/statistics/statistical-work-areas/ae-waiting-times-and-activity/) (provider-level CSVs)

## Approach
1. **Compare like with like.** The analysis uses **Type 1** (major consultant-led emergency departments) only. All-types figures mix in walk-in centres and minor injury units, which see most patients quickly and flatter the headline.
2. **Weight by volume.** National performance is total within-4-hours divided by total attendances, not an average of trust percentages, which would give a small trust the same weight as a large one.
3. **Use a funnel plot, not a league table.** A small trust's percentage swings more by chance. The funnel plot draws 95% and 99.8% control limits around the national rate that narrow as volume grows. Only trusts outside the 99.8% limit are flagged, as in standard NHS practice for comparing providers.
4. **Measure improvement fairly.** Each trust's latest 3 months are compared with the same 3 months a year earlier, removing seasonal effects such as winter pressure. Trusts with fewer than 3,000 attendances in either window are excluded.

## Outputs
```bash
pip install -e ".[dev]"
# Download monthly provider-level CSVs from the NHS England page into data/raw/
python -m nhs_ae.report data/raw --out reports/
```
| File | Contents |
|---|---|
| `reports/findings.md` | Headline figures, trusts below the 99.8% limit, most improved trusts. **Every number is computed from the data.** |
| `reports/national_trend.png` | Monthly and 12-month rolling Type 1 performance |
| `reports/funnel.png` | All trusts against national control limits |
| `reports/trust_funnel.csv` | Full table for further analysis |

Interactive dashboard:
```bash
pip install -e ".[dashboard]"
streamlit run app.py -- data/raw
```

## Findings
Paste the contents of `reports/findings.md` and the two charts here after running on the latest data, then add 2–3 sentences of your own interpretation. That interpretation is what reviewers look for.

## Robust loading
NHS England notes that column names change slightly between releases. Columns are therefore found by pattern ("attendances" + "type 1", excluding "over 4"). If a file doesn't match, the error lists the columns it does contain. The month is read from the `Period` column or the file name, revised files replace earlier versions of the same month, and the national total row is removed.

## Tests
`pytest -q` (10 tests) runs on synthetic monthly files and covers:
- Column-name variants and period formats
- Removal of the total row
- Attendance-weighted national rate
- That the funnel plot flags true outliers but **not** a small, noisy trust
- That the improvement measure detects real change
- End-to-end report generation

## Limitations
- The four-hour measure doesn't capture what happens after it: 12-hour waits from decision to admit are a separate, important metric.
- Trusts with several sites are reported as one.
- The reference line on the chart is an all-types standard, so it is not directly comparable to Type 1 figures.

## What I'd do next
- Add 12-hour decision-to-admit waits and a type-2 (single-specialty) breakdown
- Seasonal decomposition (STL) to separate trend from winter effects
- Join ONS deprivation data to see whether performance relates to the area a trust serves
