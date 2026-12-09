-- P40 schema: bronze landing + silver/fact + register + marts.
-- Grain: one row per day in fact_daily. Daily cost is computed in the
-- pipeline (see src/build_pipeline.py) as:
--   orders * cycle_time_min / 60 * 850
--   + rework_hours * 850 + defective_units * 120
-- Counterfactual / saving columns live in mart_savings_daily, built by
-- src/analysis.py from the BEFORE-period means.

CREATE TABLE bronze_daily (
    date TEXT, orders INTEGER, units INTEGER,
    cycle_time_min REAL, defective_units INTEGER, rework_hours REAL
);

CREATE TABLE load_rejected (
    date TEXT, reason TEXT
);

CREATE TABLE fact_daily (
    date TEXT PRIMARY KEY, orders INTEGER, units INTEGER,
    cycle_time_min REAL, defective_units INTEGER, rework_hours REAL,
    period TEXT CHECK (period IN ('before', 'after'))
);

CREATE TABLE dim_register (
    change_id TEXT PRIMARY KEY, date TEXT, change TEXT,
    owner TEXT, expected_effect TEXT
);

-- Analysis marts, written by src/analysis.py:
CREATE TABLE mart_control_limits (
    metric TEXT PRIMARY KEY, centre REAL, ucl REAL, lcl REAL,
    before_mean REAL, before_sd REAL, n_before INTEGER
);

CREATE TABLE mart_before_after (
    metric TEXT PRIMARY KEY, before_mean REAL, after_mean REAL,
    change_pct REAL, test TEXT, statistic REAL, p_value REAL,
    effect_size REAL, significant INTEGER, verdict TEXT
);

CREATE TABLE mart_savings_daily (
    date TEXT PRIMARY KEY, month TEXT, period TEXT,
    daily_cost REAL, counterfactual_cost REAL, saving REAL
);

CREATE TABLE mart_savings_monthly (
    month TEXT PRIMARY KEY, days INTEGER, after_days INTEGER,
    saving REAL, cumulative_saving REAL, payback_reached INTEGER
);

CREATE TABLE mart_register_measured (
    change_id TEXT PRIMARY KEY, measured_effect TEXT
);
