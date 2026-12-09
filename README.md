# P40 — Continuous Improvement Analytics Pack: prove the improvement worked, in money

**Client (SAMPLE):** Gujranwala Steel Works — fictional steel-fastener
order-fulfilment plant, Gujranwala · **Period:** Mon 2026-06-01 →
Wed 2026-10-28, 150 days · **Intervention:** Sat 2026-08-15 —
packing-station layout rebuild + pick-pack checklist + rework bench
(PKR 650,000 one-off) · **Status: SAMPLE delivery on DEMO data**
**Tools:** Python (scipy) · SQL (SQLite) · Excel (live formulas) · reportlab
**Deliverable:** `outputs/ci_report_SAMPLE.pdf` +
`outputs/ci_workbook_SAMPLE.xlsx` — a before/after measurement pack,
not another dashboard

> ⚠️ **What this is and is not.** Gujranwala Steel Works is a fictional
> plant and the 150 daily rows are demo data, generated to show the
> method. No real business, line or product is involved. What is real
> is the method: the same control-chart limits, the same statistical
> tests and the same counterfactual savings arithmetic run on a real
> plant's daily file the same way, and every number in the report is
> recomputed from the data, never typed. This pack answers a different
> question from P26: P26 reported how the process was performing
> (cycle times, bottlenecks, defect rates as a dashboard); P40
> measures whether ONE change actually worked — before vs after,
> tested, in money.

## Business question it answers

> "We spent PKR 650,000 fixing the packing line. Prove it worked — in money."

A plant that only watches a dashboard cannot answer that: the numbers
move for many reasons, and nobody knows whether the change caused the
move or the month did. This delivery answers it with control charts
whose limits come from the BEFORE period only (so the shift is
visible), proper before/after tests with p-values, an improvement
register that ties each change to its measured effect, and a savings
tracker that prices every after-day twice — what it cost, and what it
would have cost at before-period rates.

## The method (plainly stated)

**Control limits from the BEFORE period only, never recomputed.**
Cycle time and rework hours use an X-chart (individuals): centre =
before mean, UCL/LCL = mean ± 3 × before SD. Defect rate uses a
p-chart: p-bar = before defective / before units (pooled), each day's
limits = p-bar ± 3 × √(p-bar(1 − p-bar) / units that day).

**Tests:** Welch two-sample t-test for cycle time, rework hours, cost
per order and orders/day; two-proportion z-test (pooled) for the
defect rate. Significance at p < 0.05. A non-significant result is a
finding, not a failure — see orders/day below.

**Daily cost (PKR) = orders × cycle_time_min / 60 × 850
+ rework_hours × 850 + defective_units × 120.** Labour PKR 850/hour
and defective unit PKR 120 are stated assumptions, not measured
costs; change them in the workbook and every saving recalculates.
**Counterfactual cost** for an AFTER day = that day's own orders and
units priced at the BEFORE-period mean rates (47.91 min, 6.72 rework
hours, 4.17% defects). **Saving = counterfactual − actual.**

**The 2 planted defects:** 1 duplicate day row (2026-07-19, second
copy dropped) and 1 impossible row (2026-09-22, rework_hours = −2.0,
rejected — the clean copy of the same day is kept). Both sit in
`load_rejected` with their reason; the fact table holds exactly the
150 clean days.

**Limits, stated upfront:** the counterfactual assumes before-period
rates would have held without the intervention. If demand mix or
steel prices moved in the same window, part of the saving belongs to
them — the pack does not separate that. CI-04 (huddles) and CI-05
(weekly reviews) have no separately measurable effect in this window;
their value is holding the gains, and the Sep–Oct numbers show the
gains held (cycle 38.3 vs Aug 39.3 min).

## What is inside

| File | What it does |
|---|---|
| `outputs/ci_report_SAMPLE.pdf` | The deliverable: 3-page report — verdict, test table, 4 charts, register, savings by month, method + limits |
| `outputs/ci_workbook_SAMPLE.xlsx` | The deliverable: Summary (live KPIs) + Daily Data (150 rows, formulas) + Control Limits + Before-After + Savings Tracker + Register + Method |
| `outputs/ci_summary.json` | Machine-readable headline numbers — every other file reads it |
| `outputs/control_chart_cycle_time.png` | X-chart: daily cycle time vs before-period limits |
| `outputs/p_chart_defect_rate.png` | p-chart: daily defect rate vs before-period limits |
| `outputs/before_after_distributions.png` | Cycle-time histograms, before vs after |
| `outputs/cumulative_savings.png` | Monthly saving bars + cumulative line + intervention-cost line |
| `data/raw/daily_process_SAMPLE.csv` | Daily process rows: 152 rows (150 clean + 2 planted defects) |
| `data/raw/improvement_register_SAMPLE.csv` | The 5 changes (CI-01 to CI-05) |
| `data/raw/data_manifest.json` | Generation contract + planted-defect list |
| `data/processed/ci_analytics.db` | The built warehouse (SQLite — generated locally; NOT stored in the repo, rebuilds from the scripts) |
| `data/schema.sql` | Bronze + fact + register + marts DDL |
| `data/README.md` | Data dictionary + planted defects + known quirks |
| `sql/analysis_queries.sql` | The 7 analysis queries (counts, limits, p-bar, means, savings, flags, rejections) |
| `docs/method.md` + `docs/method.pdf` | The run-book: how to prove an improvement worked, on any daily file |
| `src/generate_data.py` | Makes the SAMPLE files (seed 40; NOT run on a real client file) |
| `src/build_pipeline.py` | Loads CSVs into the warehouse, enforces the load rules |
| `src/analysis.py` | Control limits, tests, savings, register effects → marts + summary JSON |
| `src/build_charts.py` | Builds the 4 charts |
| `src/build_workbook.py` | Builds the workbook: 7 sheets, live formulas incl. _xlfn. MINIFS/MAXIFS/AGGREGATE |
| `src/recalc.py` | Recalculates the workbook in LibreOffice (headless) |
| `src/build_report.py` | Builds the 3-page report PDF |
| `src/build_method.py` | Renders docs/method.md as a PDF |
| `src/checks.py` | Verification suite — 403 checks, all passing (incl. LibreOffice recalc) |
| `requirements.txt` | Pinned: `openpyxl==3.1.2`, `reportlab==5.0.1`, `matplotlib==3.8.4`, `numpy==1.26.4`, `scipy==1.11.4` (Python 3.12) |

## How it fits together

```
Daily file (152 raw rows) ──▶ bronze_daily ──▶ fact_daily (150 clean days)
   (2 rows rejected)              load_rejected (2 rows, reasons)
                                                        ▼
                              mart_control_limits (before-period only)
                              mart_before_after (tests + verdicts)
                              mart_savings_daily/monthly (counterfactual)
                              mart_register_measured
                                                        ▼
                     src/build_workbook.py ──▶ ci_workbook_SAMPLE.xlsx
                     src/build_report.py   ──▶ ci_report_SAMPLE.pdf
                     src/build_charts.py   ──▶ 4 charts
                        ▲ src/checks.py verifies all of it (403 checks)
```

## Headline numbers (SAMPLE — Gujranwala Steel Works, 150 days)

- **Total saving PKR 2,513,784 in 75 after-days (PKR 33,517 per day)**
  against a **PKR 650,000** intervention cost — **paid back in
  September 2026**, the second month. Net saving after the cost:
  **PKR 1,863,784**.
- **Cycle time 47.91 → 38.55 min per order (−19.5%)**,
  Welch t = 14.70, **p = 1.09e-30**, Cohen's d = −2.40
- **Defect rate 4.17% → 2.05% (−50.8%)**, z = −22.26,
  **p = 8.59e-110** — 1,401 fewer defective units (2,773 → 1,372)
- **Rework 6.72 → 3.20 hours per day (−52.4%)**,
  t = 23.51, **p = 1.30e-50**, d = −3.84
- **Cost per order PKR 727.32 → 569.25 (−21.7%)**,
  t = 17.18, **p = 4.96e-37**, d = −2.81
- **Orders per day 210.2 → 212.3 (+1.0%), p = 0.498 — NOT significant.**
  The plant is demand-capped: the improvement made orders faster,
  cheaper and better, not more numerous. Reported, not hidden.

## Before / after — the tests

| Metric | Before (75 days) | After (75 days) | Change | Test | p-value | Verdict |
|---|---|---|---|---|---|---|
| Cycle time per order | 47.91 min | 38.55 min | −19.5% | Welch t-test | 1.09e-30 | Improved — significant |
| Rework hours per day | 6.72 hrs | 3.20 hrs | −52.4% | Welch t-test | 1.30e-50 | Improved — significant |
| Defect rate (pooled) | 4.17% | 2.05% | −50.8% | Two-proportion z-test | 8.59e-110 | Improved — significant |
| Cost per order | PKR 727.32 | PKR 569.25 | −21.7% | Welch t-test | 4.96e-37 | Improved — significant |
| Orders per day | 210.2 | 212.3 | +1.0% | Welch t-test | 0.498 | No significant change |

## Control charts — the shift is visible, not argued

| Chart | Centre (before) | UCL | LCL | Flags before | Flags after |
|---|---|---|---|---|---|
| Cycle time (min) | 47.91 | 59.94 | 35.89 | 0 | 17 (all below LCL) |
| Rework hours | 6.72 | 9.76 | 3.67 | 0 | 55 (all below LCL) |
| Defect rate (p-bar) | 4.17% | varies by day | varies by day | 0 | 48 (all below LCL) |

Zero flags in the before period on any chart: the baseline was stable,
so the after-period shift is the intervention, not noise. Longest run
below the centre line after the change: 56 days (cycle), 75 days
(rework), 75 days (defect rate) — a sustained shift, not a blip.

## Savings by month

| Month | Days | After days | Saving (PKR) | Cumulative (PKR) | Payback? |
|---|---|---|---|---|---|
| 2026-06 | 30 | 0 | 0 | 0 | — |
| 2026-07 | 31 | 0 | 0 | 0 | — |
| 2026-08 | 31 | 17 | 538,982 | 538,982 | — |
| 2026-09 | 30 | 30 | 1,105,470 | 1,644,452 | **YES** |
| 2026-10 | 28 | 28 | 869,332 | 2,513,784 | YES |
| **Total** | **150** | **75** | **2,513,784** | — | — |

October is a 28-day month in this file, so its monthly saving is lower
than September's even though the daily saving is the same — compare
per-day, not per-month.

## Improvement register — expected vs measured

| ID | Change | Expected | Measured |
|---|---|---|---|
| CI-01 | Packing-station layout rebuild (U-shape) | Cycle time −15% | Cycle time 47.9 → 38.5 min (−19.5%) — beat it |
| CI-02 | Pick-pack checklist + photo standard | Defect rate −30% | Defect rate 4.17% → 2.05% (−50.8%) — beat it |
| CI-03 | Dedicated rework bench + first-pass check | Rework −40% | Rework 6.7 → 3.2 hrs/day (−52.4%) — beat it |
| CI-04 | Pre-shift 5-min huddle (from 1 Sep) | Hold the August gains | Sustained: Sep–Oct cycle 38.3 vs Aug 39.3 min — no drift back |
| CI-05 | Weekly control-chart review (from 15 Sep) | Catch drift within a week | No separate effect measurable — value is early warning, not a saving |

## Same logic, three ways — and they must agree

The headline numbers exist in three forms: the SQL in `sql/`, the
workbook's formulas, and the report PDF. `src/checks.py` runs all
three against the raw files and compares them — a mistake in any one
shows up as a failure. The workbook's formulas were also
recalculated in LibreOffice: every total matches the recompute
exactly, with zero error values, including the `_xlfn.`-prefixed
MINIFS/MAXIFS/AGGREGATE lookups.

## Reproduce it (2 minutes)

First time only: `pip install -r requirements.txt`

```bash
python3 src/generate_data.py   # SAMPLE data -> data/raw/
python3 src/build_pipeline.py  # CSVs -> data/processed/ci_analytics.db
python3 src/analysis.py        # limits, tests, savings -> outputs/ci_summary.json
python3 src/build_charts.py    # 4 charts
python3 src/build_workbook.py  # outputs/ci_workbook_SAMPLE.xlsx
python3 src/recalc.py          # LibreOffice recalc -> outputs/.recalc/
python3 src/build_report.py    # outputs/ci_report_SAMPLE.pdf (3 pages)
python3 src/build_method.py    # docs/method.pdf
python3 src/checks.py          # 403 checks — expect all passing
```

On a real client file, replace the two CSVs in `data/raw/` with the
client's daily file and register (same columns), set the intervention
date and rates in `src/build_pipeline.py` and `src/analysis.py`, and
re-run steps 2–9. The `.db` file is never committed; it rebuilds from
the scripts.
