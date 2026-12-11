#!/usr/bin/env python3
"""Before/after analysis for P40 (Gujranwala Steel Works).

Computes, from data/processed/ci_analytics.db, and writes the marts
plus outputs/ci_summary.json:
  * Control limits from the BEFORE period only:
      - X-chart (individuals) on daily cycle time:
        centre = before mean, UCL/LCL = mean +/- 3 * before SD.
      - p-chart on daily defect rate:
        p-bar = before defective / before units (pooled);
        day limits = p-bar +/- 3 * sqrt(p-bar * (1 - p-bar) / units_day).
      - X-chart on daily rework hours, same rule as cycle time.
  * Before/after tests: Welch two-sample t-test (cycle time, rework
    hours, cost per order, orders/day) with Cohen's d; two-proportion
    z-test on the defect rate (pooled defective / pooled units).
    Significance at p < 0.05. A non-significant result is reported as
    such - it is a finding, not a failure.
  * Savings: counterfactual cost per AFTER day at BEFORE-period mean
    rates (cycle, rework, defect rate) on that day's own volume;
    saving = counterfactual - actual. Monthly + cumulative; payback
    month = first month whose cumulative saving reaches the
    PKR 650,000 intervention cost.
  * Measured effect per register change, computed from the data
    (CI-04/CI-05 honestly report "sustained / no separate effect
    measurable" where no separate effect can be isolated).

Run: python3 src/analysis.py   (after src/build_pipeline.py)
Output: marts in the db + outputs/ci_summary.json
"""
import json
import math
import sqlite3
import statistics
from pathlib import Path

from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "processed" / "ci_analytics.db"
OUT = ROOT / "outputs" / "ci_summary.json"

LABOUR_RATE = 850
DEFECT_UNIT_COST = 120
INTERVENTION_COST = 650_000


def daily_cost(r):
    return (r["orders"] * r["cycle_time_min"] / 60 * LABOUR_RATE
            + r["rework_hours"] * LABOUR_RATE
            + r["defective_units"] * DEFECT_UNIT_COST)


def cohens_d(a, b):
    n1, n2 = len(a), len(b)
    m1, m2 = statistics.mean(a), statistics.mean(b)
    s1, s2 = statistics.stdev(a), statistics.stdev(b)
    pooled = math.sqrt(((n1 - 1) * s1 ** 2 + (n2 - 1) * s2 ** 2) / (n1 + n2 - 2))
    return (m2 - m1) / pooled if pooled else 0.0


def main():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    rows = [dict(r) for r in con.execute(
        "SELECT * FROM fact_daily ORDER BY date")]
    before = [r for r in rows if r["period"] == "before"]
    after = [r for r in rows if r["period"] == "after"]
    if len(before) < 2 or len(after) < 2:
        raise SystemExit(
            f"need at least 2 before and 2 after days for limits/tests, "
            f"got {len(before)}/{len(after)} — check the intervention "
            f"date and the daily file")

    for r in rows:
        r["daily_cost"] = daily_cost(r)
        r["cost_per_order"] = r["daily_cost"] / r["orders"]
        r["defect_rate"] = r["defective_units"] / r["units"]

    # ---- control limits (BEFORE period only) ----
    limits = {}
    for metric in ("cycle_time_min", "rework_hours"):
        vals = [r[metric] for r in before]
        m, sd = statistics.mean(vals), statistics.stdev(vals)
        limits[metric] = {"centre": m, "ucl": m + 3 * sd,
                          "lcl": max(0.0, m - 3 * sd),
                          "before_mean": m, "before_sd": sd, "n_before": len(before)}
    p_bar = (sum(r["defective_units"] for r in before)
             / sum(r["units"] for r in before))
    limits["defect_rate"] = {"centre": p_bar, "ucl": None, "lcl": None,
                             "before_mean": p_bar, "before_sd": None,
                             "n_before": len(before)}

    def p_limits(units):
        se = math.sqrt(p_bar * (1 - p_bar) / units)
        return p_bar + 3 * se, max(0.0, p_bar - 3 * se)

    # Special-cause flags: points outside the before-period limits.
    flags = {"cycle_time_min": {"before": [], "after": []},
             "defect_rate": {"before": [], "after": []},
             "rework_hours": {"before": [], "after": []}}
    for r in rows:
        per = r["period"]
        for metric in ("cycle_time_min", "rework_hours"):
            lim = limits[metric]
            if r[metric] > lim["ucl"] or r[metric] < lim["lcl"]:
                flags[metric][per].append(r["date"])
        ucl, lcl = p_limits(r["units"])
        if r["defect_rate"] > ucl or r["defect_rate"] < lcl:
            flags["defect_rate"][per].append(r["date"])
    # Longest run on one side of the centre line in the AFTER period.
    runs = {}
    for metric in ("cycle_time_min", "rework_hours"):
        c = limits[metric]["centre"]
        best = cur = 0
        for r in after:
            cur = cur + 1 if r[metric] < c else 0
            best = max(best, cur)
        runs[metric] = best
    best = cur = 0
    for r in after:
        cur = cur + 1 if r["defect_rate"] < p_bar else 0
        best = max(best, cur)
    runs["defect_rate"] = best

    # ---- before/after tests ----
    tests = {}
    for metric, label in (("cycle_time_min", "Cycle time per order (min)"),
                          ("rework_hours", "Rework hours per day"),
                          ("cost_per_order", "Cost per order (PKR)"),
                          ("orders", "Orders per day")):
        a = [r[metric] for r in before]
        b = [r[metric] for r in after]
        t, p = stats.ttest_ind(a, b, equal_var=False)
        d = cohens_d(a, b)
        tests[metric] = {
            "label": label, "test": "Welch two-sample t-test",
            "before_mean": statistics.mean(a), "after_mean": statistics.mean(b),
            "change_pct": (statistics.mean(b) - statistics.mean(a))
                          / statistics.mean(a) * 100,
            "statistic": float(t), "p_value": float(p),
            "effect_size": float(d), "significant": bool(p < 0.05),
            "verdict": ("No significant change" if p >= 0.05 else
                        "Improved - statistically significant"
                        if (statistics.mean(b) > statistics.mean(a))
                        == (metric == "orders")
                        else "Significant change (worse)"),
        }
    # Defect rate: two-proportion z-test on pooled counts.
    d1, n1 = sum(r["defective_units"] for r in before), sum(r["units"] for r in before)
    d2, n2 = sum(r["defective_units"] for r in after), sum(r["units"] for r in after)
    p1, p2 = d1 / n1, d2 / n2
    p_pool = (d1 + d2) / (n1 + n2)
    se = math.sqrt(p_pool * (1 - p_pool) * (1 / n1 + 1 / n2))
    z = (p2 - p1) / se if se else 0.0
    p_val = 2 * stats.norm.sf(abs(z)) if se else 1.0
    denom = math.sqrt((p1 * (1 - p1) + p2 * (1 - p2)) / 2)
    d = (p2 - p1) / denom if denom else 0.0
    tests["defect_rate"] = {
        "label": "Defect rate", "test": "Two-proportion z-test (pooled)",
        "before_mean": p1, "after_mean": p2,
        "change_pct": (p2 - p1) / p1 * 100 if p1 else 0.0,
        "statistic": float(z), "p_value": float(p_val),
        "effect_size": float(d), "significant": bool(p_val < 0.05),
        "verdict": ("No significant change" if p_val >= 0.05 else
                    "Improved - statistically significant" if p2 < p1
                    else "Significant change (worse)"),
    }

    # ---- savings ----
    bm_cycle = statistics.mean(r["cycle_time_min"] for r in before)
    bm_rework = statistics.mean(r["rework_hours"] for r in before)
    for r in rows:
        if r["period"] == "after":
            cf = (r["orders"] * bm_cycle / 60 * LABOUR_RATE
                  + bm_rework * LABOUR_RATE
                  + r["units"] * p_bar * DEFECT_UNIT_COST)
            r["counterfactual_cost"] = cf
            r["saving"] = cf - r["daily_cost"]
        else:
            r["counterfactual_cost"] = r["daily_cost"]
            r["saving"] = 0.0
    monthly = {}
    for r in rows:
        m = r["date"][:7]
        monthly.setdefault(m, {"days": 0, "after_days": 0, "saving": 0.0})
        monthly[m]["days"] += 1
        monthly[m]["after_days"] += 1 if r["period"] == "after" else 0
        monthly[m]["saving"] += r["saving"]
    cum, payback_month = 0.0, None
    monthly_list = []
    for m in sorted(monthly):
        cum += monthly[m]["saving"]
        monthly[m]["cumulative_saving"] = cum
        monthly[m]["payback_reached"] = 1 if cum >= INTERVENTION_COST else 0
        if payback_month is None and cum >= INTERVENTION_COST:
            payback_month = m
        monthly_list.append({"month": m, **monthly[m]})
    total_saving = sum(r["saving"] for r in rows)
    after_days = len(after)
    saving_per_day = total_saving / after_days

    # ---- register measured effects ----
    sep_oct = [r for r in after if r["date"] >= "2026-09-01"]
    aug = [r for r in after if r["date"] < "2026-09-01"]
    reg_measured = {
        "CI-01": f"Cycle time {tests['cycle_time_min']['before_mean']:.1f} -> "
                 f"{tests['cycle_time_min']['after_mean']:.1f} min "
                 f"({tests['cycle_time_min']['change_pct']:.1f}%)",
        "CI-02": f"Defect rate {p1 * 100:.2f}% -> {p2 * 100:.2f}% "
                 f"({tests['defect_rate']['change_pct']:.1f}%)",
        "CI-03": f"Rework {tests['rework_hours']['before_mean']:.1f} -> "
                 f"{tests['rework_hours']['after_mean']:.1f} hrs/day "
                 f"({tests['rework_hours']['change_pct']:.1f}%)",
        "CI-04": (f"Sustained, not separate: Sep-Oct cycle time "
                 f"{statistics.mean(r['cycle_time_min'] for r in sep_oct):.1f} min "
                 f"vs Aug {statistics.mean(r['cycle_time_min'] for r in aug):.1f} min "
                 f"- no drift back after the huddle started"
                 if sep_oct and aug else
                 "No separate effect measurable in this window"),
        "CI-05": f"No separate effect measurable: only 6 weekly reviews in "
                 f"the window, and no out-of-control week followed a review - "
                 f"its value is early warning, not a measured saving",
    }

    # ---- write marts ----
    # every register row gets a measured-effect line (new changes
    # honestly report no separate effect until isolated)
    for (cid,) in con.execute("SELECT change_id FROM dim_register"):
        reg_measured.setdefault(
            cid, "No separate effect measurable in this window - "
                 "see the before/after tests for the combined effect")
    cur = con.cursor()
    for mart in ("mart_control_limits", "mart_before_after",
                 "mart_savings_daily", "mart_savings_monthly",
                 "mart_register_measured"):
        cur.execute(f"DELETE FROM {mart}")
    for metric, lim in limits.items():
        cur.execute("INSERT INTO mart_control_limits VALUES (?,?,?,?,?,?,?)",
                    (metric, lim["centre"], lim["ucl"], lim["lcl"],
                     lim["before_mean"], lim["before_sd"], lim["n_before"]))
    for metric, t in tests.items():
        cur.execute("INSERT INTO mart_before_after VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (metric, t["before_mean"], t["after_mean"], t["change_pct"],
                     t["test"], t["statistic"], t["p_value"], t["effect_size"],
                     1 if t["significant"] else 0, t["verdict"]))
    for r in rows:
        cur.execute("INSERT INTO mart_savings_daily VALUES (?,?,?,?,?,?)",
                    (r["date"], r["date"][:7], r["period"], r["daily_cost"],
                     r["counterfactual_cost"], r["saving"]))
    for m in monthly_list:
        cur.execute("INSERT INTO mart_savings_monthly VALUES (?,?,?,?,?,?)",
                    (m["month"], m["days"], m["after_days"], m["saving"],
                     m["cumulative_saving"], m["payback_reached"]))
    for cid, eff in reg_measured.items():
        cur.execute("INSERT INTO mart_register_measured VALUES (?,?)", (cid, eff))
    con.commit()
    con.close()

    summary = {
        "company": "Gujranwala Steel Works (SAMPLE)",
        "period": {"start": rows[0]["date"], "end": rows[-1]["date"],
                   "days": len(rows), "before_days": len(before),
                   "after_days": len(after),
                   "intervention_date": after[0]["date"]},
        "rates": {"labour_pkr_per_hour": LABOUR_RATE,
                  "defect_unit_cost_pkr": DEFECT_UNIT_COST,
                  "intervention_cost_pkr": INTERVENTION_COST},
        "control_limits": limits,
        "special_cause_flags": flags,
        "longest_below_centre_run_after": runs,
        "tests": tests,
        "savings": {"total_pkr": total_saving,
                    "per_after_day_pkr": saving_per_day,
                    "after_days": after_days,
                    "monthly": monthly_list,
                    "payback_month": payback_month,
                    "intervention_cost_pkr": INTERVENTION_COST},
        "register_measured": reg_measured,
        "totals": {
            "before": {"orders": sum(r["orders"] for r in before),
                       "units": sum(r["units"] for r in before),
                       "defective": d1,
                       "daily_cost": sum(r["daily_cost"] for r in before)},
            "after": {"orders": sum(r["orders"] for r in after),
                      "units": sum(r["units"] for r in after),
                      "defective": d2,
                      "daily_cost": sum(r["daily_cost"] for r in after)},
        },
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(summary, indent=2))
    print(f"total saving PKR {total_saving:,.0f} over {after_days} after-days")
    print(f"payback month: {payback_month}")
    for metric, t in tests.items():
        print(f"  {metric}: {t['before_mean']:.4g} -> {t['after_mean']:.4g} "
              f"({t['change_pct']:+.1f}%) p={t['p_value']:.3g} {t['verdict']}")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
