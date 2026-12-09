# Data — P40 Continuous Improvement Analytics Pack

## Files

| File | Rows | What it is |
|---|---|---|
| `raw/daily_process_SAMPLE.csv` | 152 | Daily process rows as received: 150 clean days + 2 planted defects |
| `raw/improvement_register_SAMPLE.csv` | 5 | The improvement register (changes CI-01 to CI-05) |
| `raw/data_manifest.json` | — | Generation contract: seed, rates, planted-defect list |
| `processed/ci_analytics.db` | — | Built SQLite warehouse (NOT committed; rebuilds from the scripts) |
| `schema.sql` | — | Bronze + fact + register + marts DDL |

## `daily_process_SAMPLE.csv` — data dictionary

| Column | Type | Meaning |
|---|---|---|
| `date` | date (YYYY-MM-DD) | The day. 2026-06-01 to 2026-10-28, one row per day, no gaps after cleaning |
| `orders` | integer | Orders fulfilled that day |
| `units` | integer | Units packed / dispatched that day |
| `cycle_time_min` | real | Average minutes per order that day (pick + pack + seal) |
| `defective_units` | integer | Units found defective that day (rework or scrap) |
| `rework_hours` | real | Hours spent reworking defective units that day |

Derived (computed by the pipeline, never typed): `period` (before =
before 2026-08-15, after = on/after), `daily_cost`, `cost_per_order`,
`defect_rate`, counterfactual cost, saving. See `docs/method.md`.

## Planted defects (2) — the loader must catch both

| Date | Problem | Loader rule |
|---|---|---|
| 2026-07-19 | Duplicate day row (identical copy) | Second copy dropped |
| 2026-09-22 | `rework_hours = -2.0` (impossible) | Row rejected; the clean copy of the same day is kept |

Both rejected rows sit in `load_rejected` with their reason. The fact
table holds exactly the 150 clean days: 75 before, 75 after.

## `improvement_register_SAMPLE.csv` — data dictionary

| Column | Meaning |
|---|---|
| `change_id` | CI-01 to CI-05 |
| `date` | Date the change went live |
| `change` | What changed, in one sentence |
| `owner` | Who owned it |
| `expected_effect` | What the plant expected, stated before measuring |

Measured effects are computed by `src/analysis.py` into
`mart_register_measured` — they are never typed into the raw file.

## Known quirks of this SAMPLE

- October has 28 days in the file (period ends 28 Oct 2026), so its
  monthly saving is lower than September's even though the daily
  saving is the same - compare per-day, not per-month.
- August is split: 14 before days + 17 after days. Only the 17
  after days save money.
- The generation parameters (before cycle 48 min, after 38.5 min,
  defect 4.2% to 2.1%) are the settings the data was generated with,
  not measured results. Measured results are computed from the rows.
