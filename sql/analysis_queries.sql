-- P40 analysis queries (run against data/processed/ci_analytics.db).
-- Every query here has a Python twin in src/analysis.py / src/checks.py;
-- the two must agree, or the pack does not ship.

-- Q1: row counts by period (expect 75 before / 75 after).
SELECT period, COUNT(*) AS days, SUM(orders) AS orders,
       SUM(units) AS units, SUM(defective_units) AS defective
FROM fact_daily GROUP BY period;

-- Q2: control limits for cycle time from the BEFORE period only.
SELECT AVG(cycle_time_min) AS centre,
       AVG(cycle_time_min) + 3 * SQRT(AVG(cycle_time_min * cycle_time_min)
           - AVG(cycle_time_min) * AVG(cycle_time_min)) * SQRT(75.0 / 74.0) AS ucl,
       AVG(cycle_time_min) - 3 * SQRT(AVG(cycle_time_min * cycle_time_min)
           - AVG(cycle_time_min) * AVG(cycle_time_min)) * SQRT(75.0 / 74.0) AS lcl
FROM fact_daily WHERE period = 'before';
-- (SQLite has no sample-SD function; the expression above is the
--  population SD scaled to the sample SD, n/(n-1) = 75/74.)

-- Q3: pooled defect rate (p-bar) from the BEFORE period only.
SELECT 1.0 * SUM(defective_units) / SUM(units) AS p_bar
FROM fact_daily WHERE period = 'before';

-- Q4: before/after means for every tested metric.
SELECT period,
       AVG(cycle_time_min) AS mean_cycle,
       AVG(rework_hours) AS mean_rework,
       1.0 * SUM(defective_units) / SUM(units) AS defect_rate,
       AVG(orders) AS mean_orders
FROM fact_daily GROUP BY period;

-- Q5: monthly saving and cumulative saving (from the savings mart).
SELECT month, days, after_days, saving, cumulative_saving, payback_reached
FROM mart_savings_monthly ORDER BY month;

-- Q6: days outside the before-period cycle-time limits, by period
-- (limits 35.89 / 59.94 from mart_control_limits).
SELECT period, COUNT(*) AS flagged_days
FROM fact_daily
WHERE cycle_time_min < 35.88578269351902 OR cycle_time_min > 59.93821730648098
GROUP BY period;

-- Q7: rejected rows and their reasons.
SELECT date, reason FROM load_rejected ORDER BY date;
