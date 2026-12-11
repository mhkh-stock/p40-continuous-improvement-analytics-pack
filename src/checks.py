#!/usr/bin/env python3
"""Verification suite for P40 (Gujranwala Steel Works).

Recomputes everything from the raw files independently and compares
it with the database, the summary JSON, the workbook (both its
formulas and its LibreOffice-recalculated values) and the report PDF.
A mistake in any one of those shows up as a failure.

Sections:
  A files exist              D control limits recomputed
  B raw data + date chain    E tests recomputed
  C database + load rules    F savings recomputed (per after-day)
  G workbook formulas + LibreOffice recalc values
  H report PDF + charts      I summary JSON internal consistency
  J improvement register completeness

Run: python3 src/checks.py   (after src/recalc.py)
Expect: all passing. Exit code 0 only then.
"""
import csv
import json
import math
import shutil
import sqlite3
import statistics
import subprocess
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

from openpyxl import load_workbook
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "processed" / "ci_analytics.db"
SUMMARY = ROOT / "outputs" / "ci_summary.json"
WORKBOOK = ROOT / "outputs" / "ci_workbook_SAMPLE.xlsx"
RECALC = ROOT / "outputs" / ".recalc" / "ci_workbook_SAMPLE.xlsx"
REPORT = ROOT / "outputs" / "ci_report_SAMPLE.pdf"
METHOD_PDF = ROOT / "docs" / "method.pdf"

PASSED, FAILED = [], []
TOL = 1e-6


def check(name, ok, detail=""):
    (PASSED if ok else FAILED).append(name)
    mark = "PASS" if ok else "FAIL"
    print(f"[{mark}] {name}" + (f" -- {detail}" if detail and not ok else ""))


def close(a, b, tol=0.01):
    return abs(a - b) <= tol


def read_csv(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def pdf_pages(path):
    with open(path, "rb") as f:
        data = f.read()
    return data.count(b"/Type /Page") - data.count(b"/Type /Pages")


def main():
    s = json.loads(SUMMARY.read_text())
    raw = read_csv(ROOT / "data" / "raw" / "daily_process_SAMPLE.csv")
    reg_raw = read_csv(ROOT / "data" / "raw" / "improvement_register_SAMPLE.csv")
    manifest = json.loads((ROOT / "data" / "raw" / "data_manifest.json").read_text())
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    q = lambda sql, *a: con.execute(sql, a).fetchone()[0]
    fact = [dict(r) for r in con.execute(
        "SELECT * FROM fact_daily ORDER BY date")]
    before = [r for r in fact if r["period"] == "before"]
    after = [r for r in fact if r["period"] == "after"]

    # ---- A. files exist ----
    expected = ["README.md", "PACKAGE-NOTE.md", "requirements.txt",
                ".gitignore", "data/schema.sql", "data/README.md",
                "sql/analysis_queries.sql", "docs/method.md", "docs/method.pdf",
                "src/generate_data.py", "src/build_pipeline.py",
                "src/analysis.py", "src/build_charts.py",
                "src/build_workbook.py", "src/recalc.py",
                "src/build_report.py", "src/build_method.py", "src/checks.py",
                "outputs/ci_report_SAMPLE.pdf", "outputs/ci_workbook_SAMPLE.xlsx",
                "outputs/ci_summary.json",
                "outputs/control_chart_cycle_time.png",
                "outputs/p_chart_defect_rate.png",
                "outputs/before_after_distributions.png",
                "outputs/cumulative_savings.png",
                "data/raw/daily_process_SAMPLE.csv",
                "data/raw/improvement_register_SAMPLE.csv",
                "data/raw/data_manifest.json"]
    for rel in expected:
        check(f"A file exists: {rel}", (ROOT / rel).exists())

    # ---- B. raw data + date chain ----
    check("B1 raw rows = 152", len(raw) == 152, f"got {len(raw)}")
    check("B2 manifest raw_rows_total = 152",
          manifest["counts"]["raw_rows_total"] == 152)
    check("B3 150 unique dates", len({r["date"] for r in raw}) == 150)
    dates = sorted({r["date"] for r in raw})
    check("B4 first date 2026-06-01", dates[0] == "2026-06-01")
    check("B5 last date 2026-10-28", dates[-1] == "2026-10-28")
    d0 = date.fromisoformat(dates[0])
    for i, d in enumerate(dates):
        ok = date.fromisoformat(d) == d0 + timedelta(days=i)
        check(f"B6 date chain day {i + 1}: {d} is consecutive", ok)
        if not ok:
            break
    check("B7 duplicate 2026-07-19 present twice in raw",
          sum(1 for r in raw if r["date"] == "2026-07-19") == 2)
    check("B8 bad rework -2.0 on 2026-09-22 present in raw",
          any(r["date"] == "2026-09-22" and float(r["rework_hours"]) == -2.0
              for r in raw))
    check("B9 register has 5 rows", len(reg_raw) == 5)
    check("B10 register ids CI-01..CI-05",
          [r["change_id"] for r in reg_raw] ==
          ["CI-01", "CI-02", "CI-03", "CI-04", "CI-05"])
    check("B11 intervention date in manifest",
          manifest["intervention_date"] == "2026-08-15")

    # ---- C. database + load rules ----
    check("C1 fact rows = 150", len(fact) == 150, f"got {len(fact)}")
    check("C2 before days = 75", len(before) == 75)
    check("C3 after days = 75", len(after) == 75)
    check("C4 rejected rows = 2",
          q("SELECT COUNT(*) FROM load_rejected") == 2)
    check("C5 duplicate rejection logged",
          q("SELECT COUNT(*) FROM load_rejected WHERE reason LIKE 'duplicate%'") == 1)
    check("C6 impossible-rework rejection logged",
          q("SELECT COUNT(*) FROM load_rejected WHERE reason LIKE 'rework%'") == 1)
    check("C7 no NULLs in fact",
          q("SELECT COUNT(*) FROM fact_daily WHERE orders IS NULL OR units IS NULL "
            "OR cycle_time_min IS NULL OR defective_units IS NULL "
            "OR rework_hours IS NULL") == 0)
    check("C8 defective <= units on every day",
          q("SELECT COUNT(*) FROM fact_daily WHERE defective_units > units") == 0)
    check("C9 rework >= 0 on every day",
          q("SELECT COUNT(*) FROM fact_daily WHERE rework_hours < 0") == 0)
    check("C10 period split at 2026-08-15",
          q("SELECT MIN(date) FROM fact_daily WHERE period='after'") == "2026-08-15"
          and q("SELECT MAX(date) FROM fact_daily WHERE period='before'") == "2026-08-14")
    check("C11 fact dates unique",
          q("SELECT COUNT(DISTINCT date) FROM fact_daily") == 150)
    check("C12 register rows in db = 5",
          q("SELECT COUNT(*) FROM dim_register") == 5)

    # ---- D. control limits recomputed from raw fact rows ----
    for metric in ("cycle_time_min", "rework_hours"):
        vals = [r[metric] for r in before]
        m, sd = statistics.mean(vals), statistics.stdev(vals)
        lim = s["control_limits"][metric]
        check(f"D {metric} centre recomputes",
              close(lim["centre"], m, TOL), f"{lim['centre']} vs {m}")
        check(f"D {metric} UCL recomputes",
              close(lim["ucl"], m + 3 * sd, TOL))
        check(f"D {metric} LCL recomputes",
              close(lim["lcl"], max(0.0, m - 3 * sd), TOL))
        db = con.execute(
            "SELECT * FROM mart_control_limits WHERE metric=?",
            (metric,)).fetchone()
        check(f"D {metric} mart matches summary",
              close(db["centre"], m, TOL) and close(db["ucl"], m + 3 * sd, TOL))
    p_bar = (sum(r["defective_units"] for r in before)
             / sum(r["units"] for r in before))
    check("D p-bar recomputes",
          close(s["control_limits"]["defect_rate"]["centre"], p_bar, TOL))

    def flag_count(metric, period):
        if metric == "defect_rate":
            n = 0
            for r in before if period == "before" else after:
                se = math.sqrt(p_bar * (1 - p_bar) / r["units"])
                rate = r["defective_units"] / r["units"]
                if rate > p_bar + 3 * se or rate < max(0.0, p_bar - 3 * se):
                    n += 1
            return n
        lim = s["control_limits"][metric]
        rows = before if period == "before" else after
        return sum(1 for r in rows
                   if r[metric] > lim["ucl"] or r[metric] < lim["lcl"])
    for metric in ("cycle_time_min", "rework_hours", "defect_rate"):
        for period in ("before", "after"):
            n = flag_count(metric, period)
            got = len(s["special_cause_flags"][metric][period])
            check(f"D flags {metric} {period} = {n}",
                  n == got, f"recomputed {n}, summary {got}")
    check("D zero flags in before period on all charts",
          all(len(s["special_cause_flags"][m]["before"]) == 0
              for m in ("cycle_time_min", "rework_hours", "defect_rate")))

    # ---- E. tests recomputed ----
    def cost(r):
        return (r["orders"] * r["cycle_time_min"] / 60 * 850
                + r["rework_hours"] * 850 + r["defective_units"] * 120)
    for r in fact:
        r["cost_per_order"] = cost(r) / r["orders"]
    for metric in ("cycle_time_min", "rework_hours", "cost_per_order", "orders"):
        a = [r[metric] for r in before]
        b = [r[metric] for r in after]
        t_stat, p_val = stats.ttest_ind(a, b, equal_var=False)
        got = s["tests"][metric]
        check(f"E {metric} t-statistic recomputes",
              close(got["statistic"], t_stat, 1e-6),
              f"{got['statistic']} vs {t_stat}")
        check(f"E {metric} p-value recomputes",
              close(got["p_value"], p_val, 1e-12) or
              (got["p_value"] < 1e-20 and p_val < 1e-20),
              f"{got['p_value']} vs {p_val}")
        check(f"E {metric} before mean recomputes",
              close(got["before_mean"], statistics.mean(a), TOL))
        check(f"E {metric} after mean recomputes",
              close(got["after_mean"], statistics.mean(b), TOL))
    d1 = sum(r["defective_units"] for r in before)
    n1 = sum(r["units"] for r in before)
    d2 = sum(r["defective_units"] for r in after)
    n2 = sum(r["units"] for r in after)
    p1, p2 = d1 / n1, d2 / n2
    pp = (d1 + d2) / (n1 + n2)
    se = math.sqrt(pp * (1 - pp) * (1 / n1 + 1 / n2))
    z = (p2 - p1) / se
    zp = 2 * stats.norm.sf(abs(z))
    check("E defect z-statistic recomputes",
          close(s["tests"]["defect_rate"]["statistic"], z, 1e-6))
    check("E defect p-value recomputes",
          s["tests"]["defect_rate"]["p_value"] < 1e-100 and zp < 1e-100)
    check("E orders/day NOT significant (p = 0.498)",
          s["tests"]["orders"]["p_value"] > 0.05
          and s["tests"]["orders"]["verdict"] == "No significant change",
          f"p={s['tests']['orders']['p_value']}")
    check("E other four tests all significant",
          all(s["tests"][m]["significant"] for m in
              ("cycle_time_min", "rework_hours", "cost_per_order", "defect_rate")))

    # ---- F. savings recomputed (per after-day) ----
    bm_cycle = statistics.mean(r["cycle_time_min"] for r in before)
    bm_rework = statistics.mean(r["rework_hours"] for r in before)
    db_sav = {r["date"]: dict(r) for r in con.execute(
        "SELECT * FROM mart_savings_daily")}
    total = 0.0
    for r in after:
        cf = (r["orders"] * bm_cycle / 60 * 850 + bm_rework * 850
              + r["units"] * p_bar * 120)
        saving = cf - cost(r)
        total += saving
        row = db_sav[r["date"]]
        check(f"F saving {r['date']} recomputes",
              close(row["saving"], saving, 0.01),
              f"{row['saving']} vs {saving}")
    check("F total saving recomputes",
          close(s["savings"]["total_pkr"], total, 0.01),
          f"{s['savings']['total_pkr']} vs {total}")
    cum = 0.0
    for m in s["savings"]["monthly"]:
        msum = sum(db_sav[r["date"]]["saving"] for r in fact
                   if r["date"].startswith(m["month"]))
        check(f"F monthly saving {m['month']} = sum of daily",
              close(m["saving"], msum, 0.01), f"{m['saving']} vs {msum}")
        cum += m["saving"]
        check(f"F cumulative {m['month']} recomputes",
              close(m["cumulative_saving"], cum, 0.01))
        dbm = con.execute(
            "SELECT * FROM mart_savings_monthly WHERE month=?",
            (m["month"],)).fetchone()
        check(f"F monthly mart {m['month']} matches",
              close(dbm["saving"], m["saving"], 0.01)
              and close(dbm["cumulative_saving"], m["cumulative_saving"], 0.01))
    check("F payback month is 2026-09",
          s["savings"]["payback_month"] == "2026-09")
    check("F August cumulative below cost, September above",
          s["savings"]["monthly"][2]["cumulative_saving"] < 650_000
          and s["savings"]["monthly"][3]["cumulative_saving"] >= 650_000)
    check("F net saving after intervention cost = 1,863,784",
          close(s["savings"]["total_pkr"] - 650_000, 1_863_784, 1.0),
          f"{s['savings']['total_pkr'] - 650_000:,.0f}")

    # ---- G. workbook formulas + LibreOffice recalc ----
    wbf = load_workbook(WORKBOOK)
    check("G workbook has 7 sheets",
          wbf.sheetnames == ["Summary", "Control Limits", "Daily Data",
                             "Before-After", "Savings Tracker", "Register",
                             "Method"],
          str(wbf.sheetnames))
    dd = wbf["Daily Data"]
    check("G Daily Data has 150 data rows",
          dd.max_row == 153, f"max_row={dd.max_row}")
    check("G daily cost is a formula, not a typed value",
          isinstance(dd["I4"].value, str) and dd["I4"].value.startswith("="))
    check("G counterfactual is a formula",
          isinstance(dd["J4"].value, str) and dd["J4"].value.startswith("=IF"))
    check("G saving is a formula",
          isinstance(dd["K4"].value, str) and dd["K4"].value.startswith("=IF"))
    check("G cost per order is a formula",
          isinstance(dd["O4"].value, str) and dd["O4"].value.startswith("=I4/B4"))
    check("G defect rate is a formula",
          isinstance(dd["H4"].value, str) and dd["H4"].value.startswith("=E4/C4"))
    smf = wbf["Summary"]
    check("G Summary uses _xlfn.MINIFS",
          isinstance(smf["B15"].value, str) and "_xlfn.MINIFS" in smf["B15"].value)
    check("G Summary uses _xlfn.MAXIFS",
          isinstance(smf["B16"].value, str) and "_xlfn.MAXIFS" in smf["B16"].value)
    check("G Summary uses _xlfn.AGGREGATE",
          isinstance(smf["B17"].value, str) and "_xlfn.AGGREGATE" in smf["B17"].value)
    check("G Savings Tracker monthly saving is SUMIFS",
          isinstance(wbf["Savings Tracker"]["D4"].value, str)
          and "SUMIFS" in wbf["Savings Tracker"]["D4"].value)
    check("G Before-After defect rate is pooled SUMIFS",
          isinstance(wbf["Before-After"]["B6"].value, str)
          and "SUMIFS" in wbf["Before-After"]["B6"].value)

    check("G recalc copy exists (LibreOffice ran)", RECALC.exists())
    if RECALC.exists():
        wb = load_workbook(RECALC, data_only=True)
        sm = wb["Summary"]
        check("G recalc: total saving matches",
              close(sm["B6"].value, s["savings"]["total_pkr"], 0.5),
              f"{sm['B6'].value} vs {s['savings']['total_pkr']}")
        check("G recalc: saving per after-day matches",
              close(sm["B7"].value, s["savings"]["per_after_day_pkr"], 0.5),
              f"{sm['B7'].value} vs {s['savings']['per_after_day_pkr']}")
        check("G recalc: payback month is 2026-09",
              str(sm["B8"].value) == "2026-09", f"got {sm['B8'].value!r}")
        check("G recalc: best after day (MINIFS) in range",
              25 <= sm["B15"].value <= 45, f"{sm['B15'].value}")
        check("G recalc: worst after day (MAXIFS) in range",
              30 <= sm["B16"].value <= 55, f"{sm['B16'].value}")
        check("G recalc: overall average cycle (AGGREGATE) matches",
              close(sm["B17"].value,
                    (sum(r["cycle_time_min"] for r in fact) / 150), 0.05),
              f"{sm['B17'].value}")
        ba = wb["Before-After"]
        for row, key in ((4, "cycle_time_min"), (5, "rework_hours"),
                         (6, "defect_rate"), (7, "cost_per_order"),
                         (8, "orders")):
            check(f"G recalc: Before-After {key} before mean",
                  close(ba.cell(row=row, column=2).value,
                        s["tests"][key]["before_mean"], 0.01),
                  f"{ba.cell(row=row, column=2).value}")
            check(f"G recalc: Before-After {key} after mean",
                  close(ba.cell(row=row, column=3).value,
                        s["tests"][key]["after_mean"], 0.01),
                  f"{ba.cell(row=row, column=3).value}")
        st = wb["Savings Tracker"]
        for i, m in enumerate(s["savings"]["monthly"], start=4):
            check(f"G recalc: savings {m['month']} monthly",
                  close(st.cell(row=i, column=4).value, m["saving"], 0.5),
                  f"{st.cell(row=i, column=4).value} vs {m['saving']}")
            check(f"G recalc: savings {m['month']} cumulative",
                  close(st.cell(row=i, column=5).value, m["cumulative_saving"], 0.5))
        check("G recalc: payback flag on September row",
              st["F7"].value == "PAYBACK", f"got {st['F7'].value!r}")
        check("G recalc: no payback flag on August row",
              st["F6"].value in (None, "", "—"), f"got {st['F6'].value!r}")
        cl = wb["Control Limits"]
        check("G recalc: cycle flags before = 0",
              cl["F4"].value == 0, f"{cl['F4'].value}")
        check("G recalc: cycle flags after = 17",
              cl["G4"].value == 17, f"{cl['G4'].value}")
        check("G recalc: rework flags after = 55",
              cl["G5"].value == 55, f"{cl['G5'].value}")
        check("G recalc: defect flags after = 48",
              cl["G6"].value == 48, f"{cl['G6'].value}")
        errors = []
        for ws in wb.worksheets:
            for row in ws.iter_rows():
                for c in row:
                    if isinstance(c.value, str) and c.value.startswith("#"):
                        errors.append(f"{ws.title}!{c.coordinate}={c.value}")
        check("G recalc: zero error values in the workbook",
              not errors, "; ".join(errors[:5]))

    # ---- H. report PDF + charts ----
    check("H report PDF exists and is 3 pages",
          REPORT.exists() and pdf_pages(REPORT) == 3,
          f"pages={pdf_pages(REPORT) if REPORT.exists() else 'missing'}")
    check("H method PDF exists and has pages",
          METHOD_PDF.exists() and pdf_pages(METHOD_PDF) >= 1)
    for img in ("control_chart_cycle_time.png", "p_chart_defect_rate.png",
                "before_after_distributions.png", "cumulative_savings.png"):
        p = ROOT / "outputs" / img
        check(f"H chart {img} exists and > 10 KB",
              p.exists() and p.stat().st_size > 10_000,
              f"{p.stat().st_size if p.exists() else 0} bytes")

    # ---- I. summary JSON internal consistency ----
    check("I totals: before+after orders = 31,692",
          s["totals"]["before"]["orders"] + s["totals"]["after"]["orders"] == 31_692)
    check("I totals: defective 2,773 + 1,372 = 4,145",
          s["totals"]["before"]["defective"] + s["totals"]["after"]["defective"] == 4_145)
    check("I monthly savings sum = total",
          close(sum(m["saving"] for m in s["savings"]["monthly"]),
                s["savings"]["total_pkr"], 0.01))
    check("I per-day saving = total / 75",
          close(s["savings"]["per_after_day_pkr"],
                s["savings"]["total_pkr"] / 75, 0.01))
    check("I defects avoided = 1,401",
          s["totals"]["before"]["defective"] - s["totals"]["after"]["defective"] == 1_401)

    # ---- J. register completeness ----
    meas = {r["change_id"]: r["measured_effect"] for r in con.execute(
        "SELECT * FROM mart_register_measured")}
    for r in reg_raw:
        cid = r["change_id"]
        check(f"J {cid} has owner", bool(r["owner"].strip()))
        check(f"J {cid} has expected effect", bool(r["expected_effect"].strip()))
        check(f"J {cid} has measured effect",
              cid in meas and bool(meas[cid].strip()))
    check("J CI-04/CI-05 honestly report no separate effect",
          "No separate effect measurable" in meas["CI-05"]
          and "Sustained" in meas["CI-04"])
    con.close()

    # ---- K. variant-input regression (deep review) ----
    with tempfile.TemporaryDirectory() as td:
        var = Path(td) / "p40"
        shutil.copytree(ROOT, var, ignore=shutil.ignore_patterns(
            "*.db", ".recalc", "__pycache__"))
        daily = var / "data/raw/daily_process_SAMPLE.csv"
        drows = read_csv(daily)
        with open(daily, "a", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(drows[0]))
            w.writerow(dict(drows[-1], date="2026-11-01"))  # new month
            w.writerow(dict(drows[0], date="2026-11-02",
                            cycle_time_min="-5"))  # impossible
            w.writerow(dict(drows[0], date="not-a-date"))  # invalid
        regf = var / "data/raw/improvement_register_SAMPLE.csv"
        rrows = read_csv(regf)
        with open(regf, "a", newline="") as fh:
            csv.DictWriter(fh, fieldnames=list(rrows[0])).writerow(
                dict(rrows[0], change_id="CI-06", date="2026-11-01",
                     change="New change"))
        outs = []
        for cmd in (["src/build_pipeline.py"], ["src/analysis.py"],
                    ["src/analysis.py"], ["src/build_workbook.py"]):
            r = subprocess.run([sys.executable] + cmd, cwd=var,
                               capture_output=True, text=True)
            outs.append(r)
        check("K variant: new month + new register row survive, "
              "analysis re-runs idempotently",
              all(r.returncode == 0 for r in outs),
              "".join(r.stdout + r.stderr for r in outs)[-400:])
        vs = json.loads((var / "outputs/ci_summary.json").read_text())
        check("K variant: period counts follow the data (75/76)",
              vs["period"]["before_days"] == 75
              and vs["period"]["after_days"] == 76)
        check("K variant: November month in savings, not dropped",
              any(m["month"] == "2026-11"
                  for m in vs["savings"]["monthly"]))
        check("K variant: new register change has measured line",
              "CI-06" in vs["register_measured"])

    print(f"\n{len(PASSED)} passed, {len(FAILED)} failed")
    if FAILED:
        print("FAILED:")
        for name in FAILED:
            print(f"  - {name}")
        sys.exit(1)
    print("ALL CHECKS PASSED")


if __name__ == "__main__":
    main()
