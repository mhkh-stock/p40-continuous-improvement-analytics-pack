# P40 — Method: how to prove an improvement worked, in money

This is the run-book for the Continuous Improvement Analytics Pack.
It works on any plant, line or team that records one row per day.
The SAMPLE in this repo (Gujranwala Steel Works, 150 days) is the
worked example; the steps below are the method.

## 1. What you need from the client

One row per day, five columns: `date`, `orders`, `units`,
`cycle_time_min` (average minutes per order that day),
`defective_units`, `rework_hours`. Plus three facts: the date the
change went live, what the change was (for the register), and what
it cost. Nothing else is required to run the pack.

## 2. The one rule that makes it honest

Control limits are computed from the BEFORE period only and are
never recomputed on after data. If you recompute limits after the
change, the chart absorbs the improvement and shows nothing. The
before period is the baseline; the after period is judged against it.

## 3. The three charts

- **X-chart (individuals) on cycle time and on rework hours:**
  centre = before mean; UCL / LCL = mean +/- 3 x before SD.
- **p-chart on the defect rate:** p-bar = before defective /
  before units (pooled); each day's limits are
  p-bar +/- 3 x SQRT(p-bar x (1 - p-bar) / units that day), so
  busy days get tighter limits.
- **A point outside the limits is a flag.** In the BEFORE period
  it is a special cause to investigate before you trust the
  baseline. In the AFTER period, points below the lower limit are
  the improvement showing up. A run of 8+ days on one side of the
  centre line is a shift, even if no single day breaks a limit.

## 4. The tests

- Welch two-sample t-test for cycle time, rework hours, cost per
  order and orders per day (Welch because the two periods need not
  have equal variance). Cohen's d for the size of the effect.
- Two-proportion z-test (pooled) for the defect rate, because a
  rate is a proportion, not a mean of daily rates. The pooled rate
  (total defective / total units) is the number tested - never the
  average of daily percentages.
- Significance at p &lt; 0.05. A non-significant result is reported
  as a finding, not hidden: in this SAMPLE, orders per day did not
  move (p = 0.498), because demand caps volume.

## 5. The money

- Daily cost = orders x cycle_time_min / 60 x labour rate
  + rework_hours x labour rate + defective_units x defect unit cost.
  In this SAMPLE: labour PKR 850/hour, defective unit PKR 120.
  Both are stated assumptions - to change them, edit the rate
  constants in src/build_pipeline.py / src/analysis.py and rebuild
  (workbook formulas carry the rates as literal numbers).
- Counterfactual cost for an AFTER day = that day's own orders and
  units priced at the BEFORE-period mean rates. Saving for the day =
  counterfactual - actual. Before-period days save PKR 0 by
  definition.
- Payback month = first month whose cumulative saving reaches the
  intervention cost. In this SAMPLE: PKR 650,000, paid back in
  September 2026, the second month after go-live.

## 6. The register

Every change gets one row: what, when, who owned it, what was
expected, what the data measured. Changes whose effect cannot be
separated from the main intervention (here CI-04 huddles and CI-05
weekly reviews) say so plainly instead of claiming a number.

## 7. Reproduce it (2 minutes)

```bash
pip install -r requirements.txt
python3 src/generate_data.py   # SAMPLE data -> data/raw/ (seed 40)
python3 src/build_pipeline.py  # CSVs -> data/processed/ci_analytics.db
python3 src/analysis.py        # control limits, tests, savings -> outputs/ci_summary.json
python3 src/build_charts.py    # 4 charts -> outputs/
python3 src/build_workbook.py  # outputs/ci_workbook_SAMPLE.xlsx
python3 src/recalc.py          # LibreOffice recalc -> outputs/.recalc/
python3 src/build_report.py    # outputs/ci_report_SAMPLE.pdf (3 pages)
python3 src/build_method.py    # docs/method.pdf
python3 src/checks.py          # verification suite - expect all passing
```

To run it on a real client: replace `data/raw/daily_process_SAMPLE.csv`
and `data/raw/improvement_register_SAMPLE.csv` with their files (same
columns), set the intervention date and rates in `src/build_pipeline.py`
and `src/analysis.py`, and re-run from `src/build_pipeline.py`
onward (skip `src/generate_data.py` - it regenerates the SAMPLE
data and would overwrite the client's files). The `.db` file is never
committed; it rebuilds from the scripts.
