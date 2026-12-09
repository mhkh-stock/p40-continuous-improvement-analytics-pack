#!/usr/bin/env python3
"""Build the 4 P40 charts from the database + summary JSON.

1. control_chart_cycle_time.png - daily cycle time, centre/UCL/LCL from
   the BEFORE period, intervention line at 2026-08-15, special-cause
   points flagged.
2. p_chart_defect_rate.png - daily defect rate with before-period
   p-bar and variable day limits, intervention line.
3. before_after_distributions.png - cycle-time histograms before vs
   after (same bins, means marked).
4. cumulative_savings.png - monthly saving bars + cumulative line,
   intervention-cost line, payback month marked.

Run: python3 src/build_charts.py   (after src/analysis.py)
Output: outputs/*.png
"""
import json
import math
import sqlite3
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from datetime import date

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "processed" / "ci_analytics.db"
SUMMARY = ROOT / "outputs" / "ci_summary.json"
OUT = ROOT / "outputs"
INTERVENTION = date(2026, 8, 15)

plt.rcParams.update({"font.size": 10, "axes.grid": True,
                     "grid.alpha": 0.3, "figure.dpi": 150})


def load():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    rows = [dict(r) for r in con.execute(
        "SELECT f.*, s.daily_cost, s.counterfactual_cost, s.saving "
        "FROM fact_daily f JOIN mart_savings_daily s ON s.date = f.date "
        "ORDER BY f.date")]
    con.close()
    summary = json.loads(SUMMARY.read_text())
    for r in rows:
        r["d"] = date.fromisoformat(r["date"])
        r["defect_rate"] = r["defective_units"] / r["units"]
    return rows, summary


def chart_cycle(rows, s):
    lim = s["control_limits"]["cycle_time_min"]
    fig, ax = plt.subplots(figsize=(10, 4.2))
    xs = [r["d"] for r in rows]
    ys = [r["cycle_time_min"] for r in rows]
    ax.plot(xs, ys, "o-", ms=3, lw=0.8, color="#1f77b4", label="Daily cycle time")
    ax.axhline(lim["centre"], color="#2ca02c", lw=1.5, label=f"Centre (before mean {lim['centre']:.1f})")
    ax.axhline(lim["ucl"], color="#d62728", lw=1.2, ls="--", label=f"UCL {lim['ucl']:.1f}")
    ax.axhline(lim["lcl"], color="#d62728", lw=1.2, ls="--", label=f"LCL {lim['lcl']:.1f}")
    ax.axvline(INTERVENTION, color="#ff7f0e", lw=1.8, label="Intervention 15 Aug 2026")
    for d in s["special_cause_flags"]["cycle_time_min"]["before"]:
        i = next(i for i, r in enumerate(rows) if r["date"] == d)
        ax.plot(xs[i], ys[i], "s", ms=7, mfc="none", mec="#d62728", mew=1.5)
    ax.set_title("Control chart - cycle time per order (min)\nLimits from BEFORE period only; the shift after 15 Aug is the improvement")
    ax.set_ylabel("Minutes per order")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
    ax.legend(fontsize=8, loc="upper right", ncol=2)
    fig.tight_layout()
    fig.savefig(OUT / "control_chart_cycle_time.png")
    plt.close(fig)


def chart_p(rows, s):
    p_bar = s["control_limits"]["defect_rate"]["centre"]
    fig, ax = plt.subplots(figsize=(10, 4.2))
    xs = [r["d"] for r in rows]
    ys = [r["defect_rate"] * 100 for r in rows]
    ax.plot(xs, ys, "o-", ms=3, lw=0.8, color="#1f77b4", label="Daily defect rate")
    ax.axhline(p_bar * 100, color="#2ca02c", lw=1.5, label=f"p-bar (before {p_bar * 100:.2f}%)")
    ucls, lcls = [], []
    for r in rows:
        se = math.sqrt(p_bar * (1 - p_bar) / r["units"])
        ucls.append((p_bar + 3 * se) * 100)
        lcls.append(max(0.0, p_bar - 3 * se) * 100)
    ax.plot(xs, ucls, color="#d62728", lw=1.0, ls="--", label="UCL (varies with daily units)")
    ax.plot(xs, lcls, color="#d62728", lw=1.0, ls="--", label="LCL")
    ax.axvline(INTERVENTION, color="#ff7f0e", lw=1.8, label="Intervention 15 Aug 2026")
    for d in s["special_cause_flags"]["defect_rate"]["before"]:
        i = next(i for i, r in enumerate(rows) if r["date"] == d)
        ax.plot(xs[i], ys[i], "s", ms=7, mfc="none", mec="#d62728", mew=1.5)
    ax.set_title("p-chart - defect rate (%)\nLimits from BEFORE period only; points below the lower limit after 15 Aug are the improvement")
    ax.set_ylabel("Defect rate (%)")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
    ax.legend(fontsize=8, loc="upper right", ncol=2)
    fig.tight_layout()
    fig.savefig(OUT / "p_chart_defect_rate.png")
    plt.close(fig)


def chart_dist(rows, s):
    before = [r["cycle_time_min"] for r in rows if r["period"] == "before"]
    after = [r["cycle_time_min"] for r in rows if r["period"] == "after"]
    fig, ax = plt.subplots(figsize=(8, 4.2))
    bins = [x for x in range(24, 66, 2)]
    ax.hist(before, bins=bins, alpha=0.6, label="Before (75 days)", color="#1f77b4")
    ax.hist(after, bins=bins, alpha=0.6, label="After (75 days)", color="#2ca02c")
    ax.axvline(sum(before) / len(before), color="#1f77b4", lw=2, label=f"Before mean {sum(before)/len(before):.1f}")
    ax.axvline(sum(after) / len(after), color="#2ca02c", lw=2, label=f"After mean {sum(after)/len(after):.1f}")
    ax.set_title("Before / after distributions - cycle time per order (min)")
    ax.set_xlabel("Minutes per order")
    ax.set_ylabel("Days")
    ax.legend(fontsize=9)
    fig.tight_layout()
    fig.savefig(OUT / "before_after_distributions.png")
    plt.close(fig)


def chart_savings(rows, s):
    months = s["savings"]["monthly"]
    labels = [m["month"] for m in months]
    vals = [m["saving"] / 1000 for m in months]
    cum = [m["cumulative_saving"] / 1000 for m in months]
    fig, ax = plt.subplots(figsize=(8, 4.2))
    ax.bar(labels, vals, color="#2ca02c", alpha=0.8, label="Monthly saving (PKR 000)")
    ax.plot(labels, cum, "o-", color="#1f77b4", lw=2, label="Cumulative saving (PKR 000)")
    ax.axhline(650, color="#d62728", lw=1.5, ls="--", label="Intervention cost PKR 650,000")
    pb = s["savings"]["payback_month"]
    if pb in labels:
        ax.annotate(f"Payback: {pb}", xy=(labels.index(pb), cum[labels.index(pb)]),
                    xytext=(6, 12), textcoords="offset points",
                    arrowprops=dict(arrowstyle="->", color="#d62728"),
                    color="#d62728", fontweight="bold")
    ax.set_title("Savings tracker - monthly saving and cumulative saving (PKR 000)")
    ax.set_ylabel("PKR thousands")
    ax.legend(fontsize=9)
    fig.tight_layout()
    fig.savefig(OUT / "cumulative_savings.png")
    plt.close(fig)


def main():
    rows, summary = load()
    chart_cycle(rows, summary)
    chart_p(rows, summary)
    chart_dist(rows, summary)
    chart_savings(rows, summary)
    print("wrote 4 charts to outputs/")


if __name__ == "__main__":
    main()
