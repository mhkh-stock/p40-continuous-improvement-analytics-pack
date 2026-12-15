# P40 — Continuous Improvement Analytics Pack: Full Documentation

I am Muhammad Hashir. I built this pack to answer one hard question with data: did a process improvement actually work, and what was it
worth in money? This document explains the whole project in order: the problem, the data, the pipeline, the database, the statistics, the
outputs, the checks, the results, and the honest limits.

The worked example in this repo is SAMPLE data. Gujranwala Steel Works is a fictional steel-fastener order-fulfilment plant in Gujranwala.
No real business, line, or product is involved. The method is real. The same code runs on a real plant's daily file.

## 1. Overview

This is a before/after measurement pack for one improvement. It is not a dashboard. A dashboard shows how a process is doing. This pack
measures whether one change worked.

I built it for a plant manager, an operations lead, or a quality lead who has just spent money fixing a line. That person needs proof, not
opinions. The proof has to survive a simple challenge: "the numbers moved, but was it your change, or was it the month?"

The pack answers with four pieces of evidence that must agree:

- Control charts whose limits come from the before period only. The after period is judged against the old baseline. The shift is visible,
  not argued.
- Before/after statistical tests with p-values and effect sizes. A metric that did not improve is reported as a finding.
- An improvement register. Each change is tied to its measured effect, expected versus measured.
- A savings tracker in money. Every after-day is priced twice: what it cost, and what it would have cost at before rates.

The SAMPLE story is simple. On 15 Aug 2026 the plant rebuilt its packing stations, added a pick-pack checklist, and set up a dedicated
rework bench. The one-off cost was PKR 650,000. I measured 75 days before and 75 days after. The improvement worked, it paid back in
September 2026, and one metric honestly did not move: orders per day.

Tools: Python with scipy for the tests, SQL on SQLite for the warehouse, Excel with live formulas for the workbook, matplotlib for the
charts, and reportlab for the PDF report.

## 2. Business problem

The question I built this for is: "We spent PKR 650,000 fixing the packing line. Prove it worked — in money."

That question is harder than it looks. Daily numbers move for many reasons. Demand changes. Staff rotate. A busy week looks like a worse
process. A quiet week looks like a better one. A manager who only watches averages cannot separate the change from the noise.

Three traps make most before/after claims weak:

- Recomputed limits. If control limits are recalculated after the change, the chart absorbs the improvement. The new process looks "normal"
  and the shift disappears from the picture.
- Averages without tests. A mean can move by luck. Without a test, nobody knows whether the move is real or noise.
- Savings without a counterfactual. "Costs went down" is not a saving. A saving needs a fair comparison: the same days, the same volume,
  priced at the old rates.

My pack is built to avoid all three traps. Limits are frozen from the before period. Every headline metric gets a proper test. Savings are
counterfactual minus actual, day by day.

There is a fourth trap I also guard against: hiding the metric that did not improve. In this SAMPLE, orders per day went from 210.2 to
212.3. That change is not significant (p = 0.498). The plant is demand-capped. The improvement made orders faster, cheaper, and better. It
did not make them more numerous. I report that plainly in the README, the workbook, and the report.

## 3. What it delivers

The client gets a measurement pack, not a single file:

- A 3-page report PDF: verdict, test table, four charts, the register, savings by month, method, and limits.
- A 7-sheet Excel workbook with live formulas. The numbers in the workbook are calculated by Excel, not typed by me.
- Four charts as PNG files.
- A machine-readable summary JSON with every headline number.
- A run-book (method.md and method.pdf) so the client's own team can repeat the measurement on the next change.
- A SQLite warehouse with the clean fact table and five marts.
- Seven SQL analysis queries that mirror the Python logic.
- A verification suite of 407 checks that recomputes everything from the raw files and compares every output against it.

Headline results on the SAMPLE data (all verified, see §11):

- Total saving PKR 2,513,784 over 75 after-days. That is PKR 33,517 per after-day.
- Intervention cost PKR 650,000. Payback month: September 2026, the second month. Net saving after the cost: PKR 1,863,784.
- Cycle time 47.91 to 38.55 minutes per order, down 19.5%. Welch t = 14.70, p = 1.09e-30, Cohen's d = -2.40.
- Defect rate 4.17% to 2.05%, down 50.8%. Two-proportion z = -22.26, p = 8.59e-110. Defective units fell from 2,773 to 1,372, so 1,401
  fewer.
- Rework 6.72 to 3.20 hours per day, down 52.4%. Welch t = 23.51, p = 1.30e-50, d = -3.84.
- Cost per order PKR 727.32 to PKR 569.25, down 21.7%. Welch t = 17.18, p = 4.96e-37, d = -2.81.
- Orders per day 210.2 to 212.3, up 1.0%, p = 0.498. Not significant. Reported, not hidden.
- Zero out-of-control days in the before period on all three control charts. The baseline was stable.
- After the change, 17 cycle-time days, 48 defect-rate days, and 55 rework days fell below their lower limits. Every flag is on the good
  side. None is above the upper limit.

## 4. Data

All data in this repo is SAMPLE data. I generated it with a fixed seed (40) in `src/generate_data.py`. The plant, the people, and the 150
days are fictional. I label them SAMPLE in the file names, the README, the workbook, and the report.

### The daily process file

`data/raw/daily_process_SAMPLE.csv` holds 152 raw rows. 150 are clean days. 2 are planted defects, described below. The grain is one row per
day. The period is 1 Jun 2026 to 28 Oct 2026. The intervention date is 15 Aug 2026. That gives 75 before-days (1 Jun to 14 Aug) and 75
after-days (15 Aug to 28 Oct). There are no missing dates after cleaning.

| Column | Type | Meaning |
|---|---|---|
| `date` | date | The day, YYYY-MM-DD |
| `orders` | integer | Orders fulfilled that day |
| `units` | integer | Units packed and dispatched that day |
| `cycle_time_min` | real | Average minutes per order that day |
| `defective_units` | integer | Units found defective that day |
| `rework_hours` | real | Hours spent reworking defective units |

Derived values are computed by the pipeline, never typed: period (before or after), daily cost, cost per order, defect rate, counterfactual
cost, and saving.

Totals across the clean 150 days: 31,692 orders, 133,225 units, and 4,145 defective units. Before: 15,766 orders, 66,455 units, 2,773
defective. After: 15,926 orders, 66,770 units, 1,372 defective. Units per order barely moved: 4.22 before, 4.19 after. The volume mix did
not change. The process did.

### How I generated the SAMPLE

The generator draws each day from before or after parameters. Before: orders mean 210 (SD 18), cycle time mean 48.0 minutes (SD 4.5), defect
probability 4.2% per unit, rework mean 6.8 hours (SD 1.1). After: orders mean 213, cycle mean 38.5 minutes (SD 3.8), defect probability
2.1%, rework mean 3.1 hours (SD 0.8). Units are orders times 4.2, jittered by up to 3%. Defective units are drawn unit by unit. Orders are
floored at 150, cycle time at 25 minutes, rework at 0.5 hours.

These parameters are generation settings, not results. Every reported number is measured from the generated rows. The settings and the seed
are recorded in `data/raw/data_manifest.json`, the generation contract.

### The two planted defects

I planted two defects on purpose, so the load rules are proven, not just claimed:

- 19 Jul 2026 appears twice. The second copy is a duplicate day row. The loader drops it.
- 22 Sep 2026 has a second row with rework_hours = -2.0. Negative hours are impossible. The loader rejects that row and keeps the clean copy
  of the same day.

Both rejected rows land in `load_rejected` with their reason. The fact table holds exactly the 150 clean days.

### The improvement register

`data/raw/improvement_register_SAMPLE.csv` holds 5 changes. Each row has an ID, a go-live date, what changed, an owner, and the expected
effect stated before measuring.

- CI-01, 15 Aug 2026, Plant Manager: packing-station layout rebuild, straight line to U-shape. Expected cycle time down 15%.
- CI-02, 15 Aug 2026, Quality Lead: pick-pack checklist plus photo standard. Expected defect rate down 30%.
- CI-03, 15 Aug 2026, Shift Supervisor: dedicated rework bench with first-pass check. Expected rework down 40%.
- CI-04, 1 Sep 2026, Shift Supervisor: pre-shift 5-minute huddle. Expected to hold the August gains.
- CI-05, 15 Sep 2026, Plant Manager: weekly control-chart review. Expected to catch drift within a week.

Measured effects are computed by `src/analysis.py`. They are never typed into the raw file.

### Rates and costs

Labour is PKR 850 per hour. A defective unit costs PKR 120. The intervention cost PKR 650,000: layout rebuild 420,000, roller conveyor
section 150,000, training and checklists 80,000. The labour and defect rates are stated assumptions, not measured costs. I say so everywhere
they are used.

Two calendar quirks matter when reading monthly savings. August is split: 14 before-days and 17 after-days. Only the 17 after-days save
money. October has 28 days in this file, so its monthly saving is lower than September's even at the same daily rate. Compare per-day, not
per-month.

## 5. Architecture / pipeline

The pipeline has five stages: generate, load, analyse, present, verify. Each stage is a small Python script in `src/`. Scripts run in a
fixed order. Each one reads the stage before it.

```
daily CSV (152 rows) ──▶ bronze_daily (152)
                              │ load rules
                              ├──▶ load_rejected (2, with reasons)
                              └──▶ fact_daily (150 clean days)
register CSV (5 rows) ──▶ dim_register (5)
fact_daily ──▶ analysis ──▶ 5 marts + ci_summary.json
marts + summary ──▶ charts (4 PNG) + workbook (7 sheets)
summary + charts + DB ──▶ report PDF (3 pages)
method.md ──▶ method.pdf
checks.py verifies every stage against the raw files
```

Stage by stage:

- Generate (`src/generate_data.py`). SAMPLE only. Writes the two CSVs and the manifest with seed 40. Never run this on a real client file.
  It overwrites the raw files.
- Load (`src/build_pipeline.py`). Deletes any old database, applies `data/schema.sql`, lands all 152 rows in bronze, validates each row,
  drops duplicates, writes the 150 clean days to the fact table with a before/after period flag, and loads the register. It prints bronze,
  fact, rejected, before, and after counts.
- Analyse (`src/analysis.py`). Reads the fact table. Computes control limits, special-cause flags, longest runs, the five before/after
  tests, daily and monthly savings, and the measured register effects. Writes the five marts and `outputs/ci_summary.json`. It refuses to
  run with fewer than 2 before-days or 2 after-days.
- Present. `src/build_charts.py` draws the four charts from the database and summary. `src/build_workbook.py` builds the workbook with live
  formulas. `src/recalc.py` recalculates the workbook in LibreOffice so the formula values can be checked. `src/build_report.py` builds the
  3-page PDF. `src/build_method.py` renders the run-book as a PDF.
- Verify (`src/checks.py`). Recomputes everything from the raw files, independently, and compares the database, the summary, the workbook
  formulas, the recalculated values, the PDF, and the charts. 407 checks, all passing.

The summary JSON is the contract between analysis and presentation. Charts, workbook, and report read their headline numbers from it. The
report also reads the register from the database. The database file itself is never committed. It rebuilds from the scripts in seconds.

## 6. Database design

The warehouse is one SQLite file, `data/processed/ci_analytics.db`. The DDL lives in `data/schema.sql`. There are nine tables: one bronze
table, one rejection log, one fact table, one register dimension, and five analysis marts.

### bronze_daily — 152 rows

The landing table. Every raw row, as received, with the six source columns. No key. Its job is audit: what arrived is preserved before any
rule touches it. Non-numeric cells are coerced to 0 at landing. The validation stage then rejects bad rows with a reason.

### load_rejected — 2 rows

Date and reason for every rejected row. In the SAMPLE: 2026-07-19, "duplicate date row (second copy dropped)", and 2026-09-22, "rework_hours
< 0 (impossible)". This table is the proof that the load rules fired.

### fact_daily — 150 rows

The clean fact table. One row per day. `date` is the primary key. Columns: orders, units, cycle_time_min, defective_units, rework_hours, and
period. Period has a CHECK constraint: only 'before' or 'after'. Period is derived from the intervention date: before 15 Aug 2026 is
'before', on or after is 'after'. 75 rows each side.

### dim_register — 5 rows

The improvement register. `change_id` is the primary key. Columns: date, change, owner, expected_effect. Measured effects do not live here.
They are computed into a mart.

### The five marts

- `mart_control_limits` — 3 rows, one per charted metric (cycle time, rework hours, defect rate). Centre, UCL, LCL, before mean, before SD,
  and n_before. For the defect rate, UCL, LCL, and SD are NULL, because p-chart limits vary by day. Only the pooled centre, p-bar, is
  stored.
- `mart_before_after` — 5 rows, one per tested metric. Before mean, after mean, change percent, test name, statistic, p-value, effect size,
  significant flag, and verdict.
- `mart_savings_daily` — 150 rows, one per day. Month, period, daily cost, counterfactual cost, and saving. Before-days have saving 0 by
  definition.
- `mart_savings_monthly` — 5 rows, one per month. Days, after-days, saving, cumulative saving, payback flag.
- `mart_register_measured` — 5 rows. Change ID and the measured-effect sentence computed from the data.

Keys are simple on purpose. Dates and IDs are primary keys where the grain demands it. There are no foreign keys. The marts are rebuilt by
delete-and-insert on every analysis run, so re-running analysis is idempotent. Integrity comes from the loader rules and the checks, not
from constraints.

## 7. Transformation & analysis logic

### Load rules, in order

Validation runs before deduplication. That order matters: the bad 22 Sep row is both a duplicate date and impossible, and its recorded
reason must be the impossible value.

1. The date must parse as a real date, and every value must be numeric. Otherwise: "invalid date or non-numeric value".
2. Cycle time must be above 0.
3. Rework hours must be 0 or above.
4. Orders and units must be above 0.
5. Defective units must sit between 0 and units.
6. A date already accepted is a duplicate. The second copy is dropped.

The first clean copy of a day wins. A bad copy never blocks a clean copy of the same day.

### Control limits, from the before period only

This is the one rule that makes the pack honest. Limits are computed from the 75 before-days and never recomputed.

- Cycle time and rework hours use an X-chart (individuals). Centre is the before mean. UCL and LCL are mean plus or minus 3 times the before
  sample SD. The LCL is floored at 0. Cycle time: centre 47.91, UCL 59.94, LCL 35.89 minutes, SD 4.01. Rework: centre 6.72, UCL 9.76, LCL
  3.67 hours, SD 1.01.
- Defect rate uses a p-chart. P-bar is pooled: total before defective divided by total before units, 2,773 / 66,455 = 4.17%. Each day's
  limits are p-bar plus or minus 3 times the square root of p-bar(1 − p-bar) / units that day. Busy days get tighter limits. The LCL is
  floored at 0.

A point outside its limits is a special-cause flag. In the before period, a flag means investigate the baseline. In the after period, points
below the lower limit are the improvement showing up. I also count the longest run of after-days below the centre line: 56 days for cycle
time, 75 for rework, 75 for defect rate. A run that long is a sustained shift, not a blip.

### Before/after tests

Significance is p < 0.05 throughout.

- Welch two-sample t-test for cycle time, rework hours, cost per order, and orders per day. Welch, because the two periods need not have
  equal variance. Cohen's d reports the effect size with a pooled SD. The t statistic is computed before minus after, so improvements show
  as positive t. Orders per day is the exception: t = -0.68, because the after mean is slightly higher.
- Two-proportion z-test, pooled, for the defect rate. A rate is a proportion, not a mean of daily rates. The tested numbers are the pooled
  rates: 2,773/66,455 before and 1,372/66,770 after. The z statistic is after minus before, so it is negative: -22.26. The effect size
  stored for the defect rate is -0.12, computed from the two proportions. I do not headline it. The percentage drop says it better.

Verdicts are written by the code, not by me. A significant move in the good direction reads "Improved - statistically significant". Orders
per day reads "No significant change". A significant move in the bad direction would read "Significant change (worse)".

### The money

Daily cost in PKR:

```
daily_cost = orders × cycle_time_min / 60 × 850
           + rework_hours × 850
           + defective_units × 120
cost_per_order = daily_cost / orders
```

The tested cost-per-order means, PKR 727.32 and PKR 569.25, are means of the 75 daily ratios. Total cost divided by total orders gives PKR
726.73 before and PKR 568.80 after. The two views differ slightly. I test the daily series, so I report the daily mean.

Counterfactual cost for an after-day prices that day's own orders and units at before-period mean rates: 47.91 minutes, 6.72 rework hours,
4.17% defects. The rework part is a flat daily amount. The cycle part scales with orders. The defect part scales with units. Saving for the
day is counterfactual minus actual. Before-days save PKR 0 by definition.

Monthly saving is the sum of daily savings. Cumulative saving runs across months. Payback month is the first month whose cumulative saving
reaches PKR 650,000. That is September
2026. By the same daily arithmetic, the cumulative line crossed PKR 650,000 on 3 Sep 2026. The pack reports the month, not the day.

Where did the saving come from? I decomposed it. Cycle time contributed PKR 2,119,686, about 84.3% of the total. Rework contributed PKR
224,400, about 8.9%. Fewer defective units contributed PKR 169,697, about 6.7%. The layout rebuild is where the money is. That matches the
register: CI-01 first.

### Register measured effects

CI-01, CI-02, and CI-03 measured lines are formatted from the test results: cycle 47.9 to 38.5 minutes, defect rate 4.17% to 2.05%, rework
6.7 to 3.2 hours per day. All three beat their expected effects. CI-04 reports sustained, not separate: Sep–Oct cycle time 38.3 minutes
versus August 39.3 minutes, so no drift back after the huddle started. CI-05 reports no separate effect measurable. Its value is early
warning, not a saving. A new register row added later gets the same honest "no separate effect measurable" line until its effect can be
isolated. The checks prove that with a variant input.

### SQL twins

`sql/analysis_queries.sql` holds seven queries: Q1 counts by period, Q2 cycle-time limits from the before period, Q3 pooled p-bar, Q4
before/after means, Q5 monthly savings, Q6 flagged days, Q7 rejected rows. SQLite has no sample-SD function, so Q2 builds it from averages
and scales by the square root of 75/74. I ran all seven against the built database. They agree with the Python numbers. Q6 returns one row,
after = 17, because no before-day is flagged.

### Workbook formulas

The workbook carries 1,258 live formulas. Daily Data alone has 1,200: eight formula columns over 150 rows. Defect rate, daily cost,
counterfactual cost, saving, three flag columns, and cost per order are all formulas. Counterfactual and flag formulas reference the Control
Limits sheet, so the limits live in one place. Before-After means are AVERAGEIFS formulas, except the defect rate, which is pooled SUMIFS
over SUMIFS. Savings Tracker months are SUMIFS and COUNTIFS over Daily Data dates. Summary KPIs reference the other sheets, including
MINIFS, MAXIFS, and AGGREGATE lookups written with the `_xlfn.` prefix, which LibreOffice and Excel both need for post-2007 functions. The
best after-day cycle time is 29.2 minutes (10 Sep). The worst is 48.6 minutes (10 Oct). The average cycle time over all 150 days is 43.23
minutes.

## 8. Outputs

### `outputs/ci_report_SAMPLE.pdf` — 3 pages, A4

Page 1: the question, the intervention, the verdict with headline numbers, the before/after test table, the control limits and flag counts,
and how the money is counted. Page 2: the four charts in a two-by-two grid, each with a one-line caption. Page 3: the register (expected
versus measured), savings by month, and method, assumptions, and honest limits. Numbers come from the summary JSON. The register table comes
from the database.

### `outputs/ci_workbook_SAMPLE.xlsx` — 7 sheets

- Summary: 12 headline KPIs as live formulas, payback month found by INDEX and MATCH, and the written verdict.
- Control Limits: centre, UCL, LCL, and before SD per metric, with flag counts as COUNTIFS formulas over Daily Data.
- Daily Data: 150 clean days, rows 4 to 153. Source columns are values. Columns H to O are formulas.
- Before-After: before and after means as formulas, change percent as a formula, test statistic, p-value, effect size, and verdict from the
  analysis. A note explains the orders-per-day non-result.
- Savings Tracker: five months, days and after-days as COUNTIFS, saving as SUMIFS, cumulative as a running sum, PAYBACK flag where
  cumulative reaches PKR 650,000.
- Register: the five changes with owner, expected effect, and measured effect.
- Method: eight numbered lines. The cost formula, the rates as stated assumptions, the counterfactual definition, the limits rule, the
  tests, the payback rule, and the SAMPLE warning.

### Charts — 4 PNG files

- `control_chart_cycle_time.png`: daily cycle time against before-period centre, UCL, and LCL, with the intervention line at 15 Aug 2026.
  Before-period flags would be marked with squares. There are none.
- `p_chart_defect_rate.png`: daily defect rate against p-bar with variable day limits and the intervention line.
- `before_after_distributions.png`: cycle-time histograms, before versus after, same bins, both means marked. The after distribution moved
  left and narrowed. Before SD is 4.01 minutes. After SD is 3.79 minutes.
- `cumulative_savings.png`: monthly saving bars, cumulative line, intervention-cost line at PKR 650,000, and the payback month annotated.

### `outputs/ci_summary.json`

The machine-readable headline file. Period, rates, control limits, flag date lists, longest runs, all five tests, savings with the monthly
table, register measured lines, and before/after totals. Charts, workbook, and report read it.

### `docs/method.md` and `docs/method.pdf`

The run-book. What to ask the client for, the limits rule, the three charts, the tests, the money, the register, and how to reproduce the
pack. The PDF is a 3-page A4 rendering of the markdown. The markdown is the source of truth.

## 9. Data-quality checks

`src/checks.py` is the verification suite. It recomputes everything from the raw files, independently of the pipeline, and compares every
output. 407 checks. All passing. Exit code 0 only when all pass. I ran it two ways: on the delivered files as-is, 407/407, and on a clean
copy rebuilt from source with all binaries removed, 407/407 again. The regenerated raw files and summary JSON were identical to the
delivered ones.

The checks fall in eleven groups:

- A, files exist, 28 checks. Every expected file is present, from README and LICENSE inputs to the four charts.
- B, raw data and date chain, 160 checks. 152 raw rows, 150 unique dates, first and last dates, and 150 checks that the date chain is
  consecutive with no gaps. Both planted defects are present in the raw file. The register has five rows, CI-01 to CI-05. The manifest
  intervention date is 15 Aug 2026.
- C, database and load rules, 12 checks. 150 fact rows, 75 before, 75 after, 2 rejected rows with the right reasons, no NULLs, defective
  never above units, rework never negative, period split exactly at 15 Aug, dates unique, five register rows in the database.
- D, control limits recomputed, 16 checks. Centre, UCL, and LCL recomputed from fact rows for cycle time and rework, mart against summary,
  p-bar recomputed, flag counts recomputed for all three charts in both periods, and zero flags in the before period on every chart.
- E, tests recomputed, 20 checks. t statistics, p-values, and means recomputed with scipy for the four Welch tests. The defect z statistic
  and p-value recomputed from pooled counts. Orders per day confirmed not significant. The other four confirmed significant.
- F, savings recomputed, 94 checks. Every one of the 75 after-day savings recomputed and compared with the mart. Total, monthly sums,
  cumulative sums, monthly mart against summary, payback month is September 2026, August cumulative below the cost and September above, net
  saving PKR 1,863,784.
- G, workbook formulas and recalc, 46 checks. Seven sheets in order, 150 data rows, formula cells are formulas, the three `_xlfn.` lookups
  are present, SUMIFS and pooled-rate formulas are present. Then the LibreOffice-recalculated copy is read back: total saving, saving per
  day, payback month, MINIFS, MAXIFS, and AGGREGATE values, all ten Before-After means, monthly and cumulative savings, payback flags, flag
  counts 0, 17, 55, and 48, and zero error values anywhere in the workbook.
- H, report and charts, 6 checks. Report PDF exists and is exactly 3 pages. Method PDF exists with pages. Each chart exists and is larger
  than 10 KB.
- I, summary consistency, 5 checks. Orders total 31,692. Defective 2,773 plus 1,372 equals 4,145. Monthly savings sum to the total. Per-day
  saving is total over 75. Defects avoided is 1,401.
- J, register completeness, 16 checks. Every change has an owner, an expected effect, and a measured effect. CI-04 and CI-05 honestly report
  no separate effect.
- K, variant-input regression, 4 checks. The suite copies the project to a temp folder, adds a November day, an impossible cycle time, an
  invalid date, and a new register change CI-06, then rebuilds. Period counts follow the data, 75 before and 76 after. November appears in
  savings. CI-06 gets a measured line. Analysis re-runs idempotently. This group proves the pack bends to new data instead of breaking.

What the checks prove: the raw file, the database, the summary, the workbook, and the report all carry the same numbers, and those numbers
recompute from the raw rows. What they do not prove is listed in §12. In particular, the checks never execute `sql/analysis_queries.sql`. I
ran those seven queries by hand and they agree, but no check enforces it.

## 10. How to run / reproduce

You need Python 3.12 and LibreOffice. LibreOffice is only for recalculating the workbook formulas. Without it, `src/recalc.py` says so
plainly and exits non-zero, and the recalc checks fail rather than skip.

1. Install the pinned packages: `pip install -r requirements.txt` The pins are openpyxl 3.1.2, reportlab 5.0.1, matplotlib 3.8.4, numpy
   1.26.4, and scipy 1.11.4.
2. SAMPLE only: `python3 src/generate_data.py` This writes the SAMPLE CSVs and manifest into `data/raw/`. On a real client file, skip this
   step. Put the client's daily file and register in `data/raw/` with the same columns instead. The generator overwrites whatever is there.
3. Build the warehouse and run the analysis: `python3 src/build_pipeline.py && python3 src/analysis.py` Expect bronze=152, fact=150,
   rejected=2, before=75, after=75, total saving PKR 2,513,784, payback 2026-09.
4. Build the presentation files: `python3 src/build_charts.py && python3 src/build_workbook.py && python3 src/recalc.py && python3
   src/build_report.py && python3 src/build_method.py`
5. Verify: `python3 src/checks.py` Expect 407 passed, 0 failed, ALL CHECKS PASSED.

For a real client, three settings must change with the data: the intervention date, the labour and defect rates, and the intervention cost.
They are constants in the scripts, mainly `src/build_pipeline.py` and `src/analysis.py`, with copies in the chart, workbook, and report
builders. Change them in every place they appear, then re-run steps 3 to 5. The database file is never committed. It rebuilds from the
scripts.

## 11. Results

All results below are SAMPLE results, measured from the 150 clean days. Every number recomputes from the raw file. The checks in §9 are the
evidence.

### The tests

| Metric | Before (75 days) | After (75 days) | Change | Test | Statistic | p-value | d |
|---|---|---|---|---|---|---|---|
| Cycle time | 47.91 min | 38.55 min | -19.5% | Welch t | 14.70 | 1.09e-30 | -2.40 |
| Rework | 6.72 hrs/day | 3.20 hrs/day | -52.4% | Welch t | 23.51 | 1.30e-50 | -3.84 |
| Defect rate | 4.17% | 2.05% | -50.8% | Two-prop. z | -22.26 | 8.59e-110 | -0.12 |
| Cost per order | PKR 727.32 | PKR 569.25 | -21.7% | Welch t | 17.18 | 4.96e-37 | -2.81 |
| Orders per day | 210.2 | 212.3 | +1.0% | Welch t | -0.68 | 0.498 | +0.11 |

Four metrics improved, all significant. Orders per day did not move. That is the demand cap showing up in the data, and it strengthens the
rest of the story: the same volume now costs less and fails less.

### The control charts

| Chart | Centre | UCL | LCL | Flags before | Flags after |
|---|---|---|---|---|---|
| Cycle time (min) | 47.91 | 59.94 | 35.89 | 0 | 17, all below LCL |
| Rework (hrs) | 6.72 | 9.76 | 3.67 | 0 | 55, all below LCL |
| Defect rate | 4.17% | varies | varies | 0 | 48, all below LCL |

Zero flags before the change means the baseline was stable. The after-period flags are all on the good side. Longest runs below the centre
line after the change: 56 days cycle, 75 days rework, 75 days defect rate. Every after-day had a defect rate and rework below the old
centre. This is a level shift, not a lucky week.

### The money

| Month | Days | After-days | Saving (PKR) | Cumulative (PKR) | Payback |
|---|---|---|---|---|---|
| 2026-06 | 30 | 0 | 0 | 0 | — |
| 2026-07 | 31 | 0 | 0 | 0 | — |
| 2026-08 | 31 | 17 | 538,982 | 538,982 | — |
| 2026-09 | 30 | 30 | 1,105,470 | 1,644,452 | YES |
| 2026-10 | 28 | 28 | 869,332 | 2,513,784 | YES |
| Total | 150 | 75 | 2,513,784 | — | — |

Saving per after-day: August PKR 31,705, September PKR 36,849, October PKR 31,048. Overall PKR 33,517 per day. Total daily cost fell from
PKR 11,457,634 over the before period to PKR 9,058,694 over the after period, on slightly more orders. Net of the PKR 650,000 intervention
cost, the saving is PKR 1,863,784. Cycle time drove about 84% of it.

### The register

- CI-01 layout rebuild: expected cycle down 15%. Measured 47.9 to 38.5 minutes, down 19.5%. Beat the target.
- CI-02 checklist and photo standard: expected defects down 30%. Measured 4.17% to 2.05%, down 50.8%. Beat the target.
- CI-03 rework bench: expected rework down 40%. Measured 6.7 to 3.2 hours per day, down 52.4%. Beat the target.
- CI-04 huddles: expected to hold the gains. Sep–Oct cycle 38.3 minutes versus August 39.3 minutes. No drift back.
- CI-05 weekly reviews: no separate effect measurable in this window. Six Monday reviews fell between 15 Sep and 28 Oct. The value is early
  warning, not a saving.

One caution belongs with the register. CI-01, CI-02, and CI-03 all went live on the same day. The design measures the combined intervention.
It cannot prove which of the three caused which share. The measured lines match each change to its target metric. That is a fair reading,
not a separation.

## 12. Limitations & honest notes

I state these plainly so nobody over-reads the pack.

- SAMPLE data. The plant is fictional and the improvement was planted by the generator. The tests prove the method detects a real shift.
  They do not prove any real plant improved. On real data the effects will be smaller and messier, and the pack is built to say so.
- The counterfactual is an assumption. It holds before-period rates fixed and prices after-days at those rates. If demand mix, steel prices,
  staffing, or seasonality moved in the same window, part of the saving belongs to them. The pack does not separate that. There is no
  control line and no adjustment for weekday or season. Daily rows are treated as independent. Real daily data often is not.
- Three changes, one date. CI-01 to CI-03 cannot be separated from each other. CI-04's Sep–Oct versus August comparison is a 58-day window
  against 17 days, with no test. CI-05's measured line, including the six reviews, is a fixed sentence in the code, not a computed result. I
  verified the six Mondays by calendar. The code does not count them.
- Rates are assumptions. Labour PKR 850 per hour and defect cost PKR 120 are stated, not measured. Change them and the savings change. The
  README and method say to change them in the workbook. In truth the workbook formulas carry the rates as literal numbers. There are no rate
  input cells. Editing the Method sheet text changes nothing. To reprice, edit the constants and rebuild, or edit the Daily Data formulas.
- Constants are duplicated. Intervention date, rates, cost, company name, and several result sentences are hardcoded in more than one
  script. The workbook Method lines quote 47.91 minutes, 6.72 hours, and 4.17% as text. Summary notes quote p-values as text. The report
  quotes effect sizes as text. On new data, numbers follow the data but those labels do not, until the builders are edited. The variant
  checks prove counts, months, and register rows follow the data. They do not prove the labels do.
- The method run-book has a dangerous step number. Its reproduce list says re-run steps 2 to 9 on a client file, and its step 2 is the
  SAMPLE generator. Following that literally would overwrite the client's CSVs. The README gives the safe version. Skip the generator on
  real data.
- Loader edges. Missing dates are not detected. A gap in the daily file passes silently, and monthly day counts simply shrink. A missing
  column crashes the loader instead of rejecting rows. Decimal orders or units are rejected as non-numeric. There is no check on units per
  order, cycle outliers, or rework against defective count. Bronze coerces non-numeric cells to 0 before validation rejects the row.
  Register rows are not validated. A duplicate change ID crashes on the primary key.
- No foreign keys. Mart and register tables rely on the builder order and the checks. Nothing stops a hand-edited database from holding a
  measured line for a change that does not exist.
- Charts have fixed edges. Histogram bins run 24 to 64 minutes in steps of 2, and the legend says 75 days. The savings chart cost line is
  fixed at 650 (PKR thousands). Only before-period flags get square markers. After-period flags are visible below the limits but are not
  marked. The run rule in the method, 8 or more days on one side of the centre, is described but not flagged by the code. Only the longest
  run is counted.
- Workbook ranges are built for the data at build time. Daily Data formulas cover rows 4 to 153. Adding a day by hand in Excel does not
  extend the Summary, Before-After, or Savings formulas. Rebuild the workbook instead. Control Limits values are typed from the summary, not
  formulas, so editing before-period rows does not move the limits. That is partly by design. Limits should stay frozen. But the reader
  should know which cells are live and which are not: test statistics, p-values, verdicts, register measured lines, and limit values are
  values, not formulas.
- Checks pin the SAMPLE. Counts, dates, flag numbers, totals, payback month, and net saving are asserted as constants. That is right for a
  verification suite on a known sample. It means the suite fails on a real client file until the pinned values are updated. The checks also
  need the database, summary, workbook, and LibreOffice recalc copy to exist first. On a fresh clone they fail until the build steps run.
  The SQL file is never executed by the checks.
- Statistics edges. Five tests run with no multiple-testing correction. Cost per order is built from the same cycle, rework, and defect
  numbers, so it is not independent evidence. The defect z-test treats every unit as an independent trial. The defect effect size uses a
  simple two-proportion formula, not a standard Cohen's h. Payback is reported by month, not by day. Savings exclude ongoing costs of the
  new layout, discounting, and tax.
- Small presentation faults. The method PDF shows markdown bold markers as literal asterisks, because the renderer only handles headings,
  bullets, and code lines. The report register table drops the owner column. P-values in the report are rounded to two significant figures.
- What the pack does not do. No live dashboard, no scheduled refresh, no forecast, and no recommendation on what to change next. It measures
  one change that already happened. A change with fewer than 30 after-days can be measured, but the tests are weaker and the pack should say
  so.

None of these limits changes the SAMPLE verdict. They mark where the method stops and judgement starts.

## 13. File structure

Every file in the repo, one line each. The database and the recalc copy are built locally and are not committed.

```
p40-continuous-improvement-analytics-pack/
├── README.md                  Project overview, method, headline numbers
├── DOCUMENTATION.md           This full documentation
├── PACKAGE-NOTE.md            Service package note: tiers and honest note
├── LICENSE                    Copyright notice, all rights reserved
├── requirements.txt           Pinned Python packages
├── .gitignore                 Built artefacts never committed
├── data/
│   ├── README.md              Data dictionary, planted defects, quirks
│   ├── schema.sql             Bronze, fact, register, and mart DDL
│   ├── raw/
│   │   ├── daily_process_SAMPLE.csv        152 raw daily rows
│   │   ├── improvement_register_SAMPLE.csv 5 register changes
│   │   └── data_manifest.json              Seed, rates, defect list
│   └── processed/
│       └── ci_analytics.db    Built SQLite warehouse, not committed
├── sql/
│   └── analysis_queries.sql   Seven analysis queries, Q1 to Q7
├── docs/
│   ├── method.md              Run-book: prove an improvement worked
│   └── method.pdf             Run-book rendered as a 3-page PDF
├── src/
│   ├── generate_data.py       Makes the SAMPLE files, seed 40
│   ├── build_pipeline.py      Loads CSVs, enforces the load rules
│   ├── analysis.py            Limits, tests, savings, register effects
│   ├── build_charts.py        Builds the four charts
│   ├── build_workbook.py      Builds the 7-sheet live-formula workbook
│   ├── recalc.py              Recalculates the workbook in LibreOffice
│   ├── build_report.py        Builds the 3-page report PDF
│   ├── build_method.py        Renders method.md as method.pdf
│   └── checks.py              Verification suite, 407 checks
└── outputs/
    ├── ci_report_SAMPLE.pdf          3-page client report
    ├── ci_workbook_SAMPLE.xlsx       7-sheet live-formula workbook
    ├── ci_summary.json               Machine-readable headlines
    ├── control_chart_cycle_time.png  X-chart, cycle time
    ├── p_chart_defect_rate.png       p-chart, defect rate
    ├── before_after_distributions.png Cycle-time histograms
    ├── cumulative_savings.png        Monthly and cumulative savings
    └── .recalc/                      LibreOffice recalc copy, local only
```

I keep the structure flat and boring on purpose. Raw data in one place, code in one place, outputs in one place. Anyone who clones the repo
can rebuild every number from the raw files and prove it with one command: `python3 src/checks.py`.