#!/usr/bin/env python3
"""Load the SAMPLE daily process file into SQLite (P40).

Bronze -> silver -> gold, with the load rules proven against the two
planted defects:
  * duplicate date row (2026-07-19, second copy) -> dropped
  * impossible rework_hours (-2.0 on 2026-09-22) -> row rejected, the
    clean copy of the same day is kept
Rejected rows land in load_rejected with their reason; the fact table
holds exactly the 150 clean days.

Daily cost (stated method, recomputed everywhere):
  daily_cost = orders * cycle_time_min / 60 * 850
             + rework_hours * 850
             + defective_units * 120
  cost_per_order = daily_cost / orders
Counterfactual cost for an AFTER day = what that day would have cost
at the BEFORE-period mean cycle time, mean rework hours and pooled
defect rate, applied to that day's own orders and units.
  saving_day = counterfactual - actual   (AFTER days only, else 0)

Run: python3 src/build_pipeline.py
Output: data/processed/ci_analytics.db (+ summary inputs for analysis)
"""
import csv
import json
from datetime import date
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
DB = ROOT / "data" / "processed" / "ci_analytics.db"
SCHEMA = ROOT / "data" / "schema.sql"

INTERVENTION = "2026-08-15"
LABOUR_RATE = 850
DEFECT_UNIT_COST = 120


def _is_num(v):
    try:
        float(v); return True
    except (TypeError, ValueError):
        return False


def main():
    DB.parent.mkdir(parents=True, exist_ok=True)
    if DB.exists():
        DB.unlink()
    con = sqlite3.connect(DB)
    con.executescript(SCHEMA.read_text())
    cur = con.cursor()

    with open(RAW / "daily_process_SAMPLE.csv", newline="") as f:
        raw_rows = list(csv.DictReader(f))
    cur.executemany(
        "INSERT INTO bronze_daily VALUES (?,?,?,?,?,?)",
        [(r["date"],
          int(r["orders"]) if r["orders"].strip().lstrip("-").isdigit() else 0,
          int(r["units"]) if r["units"].strip().lstrip("-").isdigit() else 0,
          float(r["cycle_time_min"]) if _is_num(r["cycle_time_min"]) else 0,
          int(r["defective_units"]) if r["defective_units"].strip().lstrip("-").isdigit() else 0,
          float(r["rework_hours"]) if _is_num(r["rework_hours"]) else 0)
         for r in raw_rows])

    # Silver: validate each row first (impossible values), then drop
    # duplicate dates (keep first). Validity before dedupe matters: the
    # bad 2026-09-22 row is a duplicate date AND impossible, and its
    # reason must be the impossible value, not the duplicate.
    seen, rejected, clean = set(), [], []
    for r in raw_rows:
        d = r["date"]
        try:
            date.fromisoformat(d)
            nums_ok = (int(r["orders"]) > 0 and int(r["units"]) > 0
                       and float(r["cycle_time_min"]) > 0
                       and int(r["defective_units"]) >= 0
                       and float(r["rework_hours"]) >= 0)
        except (ValueError, TypeError):
            rejected.append((d, "invalid date or non-numeric value"))
            continue
        if float(r["cycle_time_min"]) <= 0:
            rejected.append((d, "cycle_time_min <= 0 (impossible)"))
            continue
        if float(r["rework_hours"]) < 0:
            rejected.append((d, "rework_hours < 0 (impossible)"))
            continue
        if int(r["orders"]) <= 0 or int(r["units"]) <= 0:
            rejected.append((d, "orders/units <= 0"))
            continue
        if int(r["defective_units"]) < 0 or int(r["defective_units"]) > int(r["units"]):
            rejected.append((d, "defective_units outside 0..units"))
            continue
        if d in seen:
            rejected.append((d, "duplicate date row (second copy dropped)"))
            continue
        seen.add(d)
        clean.append(r)
    cur.executemany("INSERT INTO load_rejected VALUES (?,?)", rejected)
    cur.executemany(
        "INSERT INTO fact_daily VALUES (?,?,?,?,?,?,?)",
        [(r["date"], int(r["orders"]), int(r["units"]),
          float(r["cycle_time_min"]), int(r["defective_units"]),
          float(r["rework_hours"]),
          "before" if r["date"] < INTERVENTION else "after")
         for r in clean])

    with open(RAW / "improvement_register_SAMPLE.csv", newline="") as f:
        reg = list(csv.DictReader(f))
    cur.executemany(
        "INSERT INTO dim_register VALUES (?,?,?,?,?)",
        [(r["change_id"], r["date"], r["change"], r["owner"],
          r["expected_effect"]) for r in reg])
    con.commit()

    n_raw = cur.execute("SELECT COUNT(*) FROM bronze_daily").fetchone()[0]
    n_fact = cur.execute("SELECT COUNT(*) FROM fact_daily").fetchone()[0]
    n_rej = cur.execute("SELECT COUNT(*) FROM load_rejected").fetchone()[0]
    n_before = cur.execute(
        "SELECT COUNT(*) FROM fact_daily WHERE period='before'").fetchone()[0]
    n_after = cur.execute(
        "SELECT COUNT(*) FROM fact_daily WHERE period='after'").fetchone()[0]
    con.close()
    print(f"bronze={n_raw} fact={n_fact} rejected={n_rej} "
          f"before={n_before} after={n_after}")
    print(f"wrote {DB}")


if __name__ == "__main__":
    main()
