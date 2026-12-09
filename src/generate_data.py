#!/usr/bin/env python3
"""Generate the SAMPLE daily process data for P40 (Gujranwala Steel Works).

One improvement intervention with a known boundary: the packing-station
layout rebuild + pick-pack checklist + rework bench, live from
2026-08-15. 150 days total: 75 BEFORE (2026-06-01 -> 2026-08-14) and
75 AFTER (2026-08-15 -> 2026-10-28).

Planted defects (2, so the loader's DQ rules can be proven):
  * 2026-07-19 appears twice (duplicate day row) - the second copy is dropped.
  * 2026-09-22 has rework_hours = -2.0 (impossible) - the row is rejected.
Clean days: 150. Raw rows: 152.

Rates (stated assumptions, also in data_manifest.json):
  * Labour rate PKR 850/hour, applied to cycle time and rework hours.
  * Defective unit cost PKR 120 (scrap / replace).
  * Intervention one-off cost PKR 650,000 (layout 420,000 + conveyor
    section 150,000 + training & checklists 80,000).

Deterministic: seed 40. Run: python3 src/generate_data.py
Outputs: data/raw/daily_process_SAMPLE.csv,
         data/raw/improvement_register_SAMPLE.csv,
         data/raw/data_manifest.json
"""
import csv
import json
import random
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"

SEED = 40
START = date(2026, 6, 1)
DAYS = 150
INTERVENTION = date(2026, 8, 15)
LABOUR_RATE = 850
DEFECT_UNIT_COST = 120
INTERVENTION_COST = 650_000

# Before-period process parameters (daily means)
BEFORE = {"orders": 210, "orders_sd": 18, "units_per_order": 4.2,
          "cycle": 48.0, "cycle_sd": 4.5, "defect_p": 0.042,
          "rework": 6.8, "rework_sd": 1.1}
# After-period process parameters - the improvement, planted
AFTER = {"orders": 213, "orders_sd": 18, "units_per_order": 4.2,
         "cycle": 38.5, "cycle_sd": 3.8, "defect_p": 0.021,
         "rework": 3.1, "rework_sd": 0.8}

REGISTER = [
    {"change_id": "CI-01", "date": "2026-08-15",
     "change": "Packing-station layout rebuild (straight line -> U-shape) "
               "so packers no longer walk back for boxes",
     "owner": "Plant Manager (A. Gujjar)",
     "expected_effect": "Cycle time per order down 15% (48 -> ~41 min)"},
    {"change_id": "CI-02", "date": "2026-08-15",
     "change": "Pick-pack checklist + photo standard at each station "
               "(right part, right qty, photo before sealing)",
     "owner": "Quality Lead (S. Bibi)",
     "expected_effect": "Defect rate down 30% (4.2% -> ~2.9%)"},
    {"change_id": "CI-03", "date": "2026-08-15",
     "change": "Dedicated rework bench with first-pass check, so rework "
               "stops interrupting the main line",
     "owner": "Shift Supervisor (M. Aslam)",
     "expected_effect": "Rework hours down 40% (6.8 -> ~4.1 hrs/day)"},
    {"change_id": "CI-04", "date": "2026-09-01",
     "change": "Pre-shift 5-minute huddle: yesterday's control chart, "
               "today's target, one thing to watch",
     "owner": "Shift Supervisor (M. Aslam)",
     "expected_effect": "Hold the August gains - no drift back in Sep-Oct"},
    {"change_id": "CI-05", "date": "2026-09-15",
     "change": "Weekly control-chart review with the plant manager "
               "(every Monday, 30 min, chart on the wall)",
     "owner": "Plant Manager (A. Gujjar)",
     "expected_effect": "Catch any drift within a week, before it costs money"},
]


def gen_day(rng, day, params):
    orders = max(150, int(round(rng.gauss(params["orders"], params["orders_sd"]))))
    units = int(round(orders * params["units_per_order"]
                      * rng.uniform(0.97, 1.03)))
    cycle = round(max(25.0, rng.gauss(params["cycle"], params["cycle_sd"])), 1)
    defective = sum(1 for _ in range(units) if rng.random() < params["defect_p"])
    rework = round(max(0.5, rng.gauss(params["rework"], params["rework_sd"])), 1)
    return {"date": day.isoformat(), "orders": orders, "units": units,
            "cycle_time_min": cycle, "defective_units": defective,
            "rework_hours": rework}


def main():
    rng = random.Random(SEED)
    RAW.mkdir(parents=True, exist_ok=True)
    rows = []
    for i in range(DAYS):
        day = START + timedelta(days=i)
        params = BEFORE if day < INTERVENTION else AFTER
        rows.append(gen_day(rng, day, params))

    # Planted defect 1: duplicate of 2026-07-19 (same values, second copy).
    dup = dict(next(r for r in rows if r["date"] == "2026-07-19"))
    rows.append(dup)
    # Planted defect 2: impossible rework hours on 2026-09-22.
    bad = dict(next(r for r in rows if r["date"] == "2026-09-22"))
    bad["rework_hours"] = -2.0
    rows.append(bad)
    rows.sort(key=lambda r: r["date"])

    with open(RAW / "daily_process_SAMPLE.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["date", "orders", "units",
                                          "cycle_time_min", "defective_units",
                                          "rework_hours"])
        w.writeheader()
        w.writerows(rows)

    with open(RAW / "improvement_register_SAMPLE.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["change_id", "date", "change",
                                          "owner", "expected_effect"])
        w.writeheader()
        w.writerows(REGISTER)

    manifest = {
        "project": "P40 Continuous Improvement Analytics Pack",
        "company_sample": "Gujranwala Steel Works (fictional)",
        "seed": SEED,
        "period": {"start": START.isoformat(),
                   "end": (START + timedelta(days=DAYS - 1)).isoformat(),
                   "days": DAYS},
        "intervention_date": INTERVENTION.isoformat(),
        "before_days": 75, "after_days": 75,
        "rates": {"labour_pkr_per_hour": LABOUR_RATE,
                  "defect_unit_cost_pkr": DEFECT_UNIT_COST,
                  "intervention_cost_pkr": INTERVENTION_COST},
        "before_params": BEFORE, "after_params": AFTER,
        "counts": {"raw_rows_total": len(rows), "clean_days": DAYS},
        "planted_defects": [
            {"date": "2026-07-19", "problem": "duplicate day row",
             "rule": "second copy dropped"},
            {"date": "2026-09-22", "problem": "rework_hours = -2.0 (impossible)",
             "rule": "row rejected, day kept from its clean copy"},
        ],
        "note": "SAMPLE data generated with a fixed seed. The process "
                "parameters above are the generation settings, not "
                "measured results - measured results are computed from "
                "the generated rows by src/analysis.py.",
    }
    with open(RAW / "data_manifest.json", "w") as f:
        json.dump(manifest, f, indent=2)
    print(f"wrote {len(rows)} raw rows "
          f"({DAYS} clean days + 2 planted defects)")
    print(f"wrote {len(REGISTER)} register entries")


if __name__ == "__main__":
    main()
