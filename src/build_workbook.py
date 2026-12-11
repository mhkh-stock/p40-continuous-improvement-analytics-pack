#!/usr/bin/env python3
"""Build the P40 Excel workbook (live formulas throughout).

Sheets:
  Summary         headline KPIs as live formulas over the other sheets
                  (incl. _xlfn.MINIFS / _xlfn.MAXIFS / _xlfn.AGGREGATE -
                  post-2007 functions MUST carry the _xlfn. prefix or
                  LibreOffice shows #NAME? / #VALUE!)
  Daily Data      150 clean days; defect rate, daily cost, counterfactual
                  cost and saving are formulas, not typed values
  Control Limits  limits from the BEFORE period + flag counts (formulas)
  Before-After    means via AVERAGEIFS + the test results from analysis
  Savings Tracker monthly saving via SUMIFS + cumulative + payback flag
  Register        the 5 changes with expected vs measured effect
  Method          rates, cost formula, counterfactual definition

Run: python3 src/build_workbook.py   (after src/analysis.py)
Output: outputs/ci_workbook_SAMPLE.xlsx
"""
import json
import sqlite3
from datetime import date
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "processed" / "ci_analytics.db"
SUMMARY = ROOT / "outputs" / "ci_summary.json"
OUT = ROOT / "outputs" / "ci_workbook_SAMPLE.xlsx"

LABOUR = 850
DEFECT_COST = 120
INTERVENTION_COST = 650_000

HDR_FILL = PatternFill("solid", fgColor="1F4E79")
HDR_FONT = Font(bold=True, color="FFFFFF")
TITLE_FONT = Font(bold=True, size=14)
BOLD = Font(bold=True)
MONEY = '#,##0'
MONEY2 = '#,##0.00'
PCT = '0.00%'


def header(ws, row, cols):
    for j, c in enumerate(cols, start=1):
        cell = ws.cell(row=row, column=j, value=c)
        cell.font = HDR_FONT
        cell.fill = HDR_FILL
        cell.alignment = Alignment(wrap_text=True, vertical="center")


def main():
    s = json.loads(SUMMARY.read_text())
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    rows = [dict(r) for r in con.execute(
        "SELECT * FROM fact_daily ORDER BY date")]
    reg = [dict(r) for r in con.execute(
        "SELECT * FROM dim_register ORDER BY change_id")]
    meas = {r["change_id"]: r["measured_effect"] for r in con.execute(
        "SELECT * FROM mart_register_measured")}
    con.close()
    last = 3 + len(rows)  # last Daily Data row
    n_before = s["period"]["before_days"]
    n_after = s["period"]["after_days"]

    wb = Workbook()

    # ---------- Control Limits (built first: Daily formulas reference it) ----------
    cl = wb.active
    cl.title = "Control Limits"
    cl["A1"] = f"Control limits - computed from the BEFORE period only ({n_before} days)"
    cl["A1"].font = TITLE_FONT
    header(cl, 3, ["Metric", "Centre (before mean)", "UCL", "LCL",
                   "Before SD", "Flags in BEFORE", "Flags in AFTER"])
    lim = s["control_limits"]
    cl_data = [
        ("Cycle time per order (min)", lim["cycle_time_min"]["centre"],
         lim["cycle_time_min"]["ucl"], lim["cycle_time_min"]["lcl"],
         lim["cycle_time_min"]["before_sd"]),
        ("Rework hours per day", lim["rework_hours"]["centre"],
         lim["rework_hours"]["ucl"], lim["rework_hours"]["lcl"],
         lim["rework_hours"]["before_sd"]),
        ("Defect rate (p-bar, pooled)", lim["defect_rate"]["centre"],
         None, None, None),
    ]
    for i, (name, centre, ucl, lcl, sd) in enumerate(cl_data, start=4):
        cl.cell(row=i, column=1, value=name)
        cl.cell(row=i, column=2, value=centre).number_format = '0.0000'
        if ucl is not None:
            cl.cell(row=i, column=3, value=ucl).number_format = '0.00'
            cl.cell(row=i, column=4, value=lcl).number_format = '0.00'
            cl.cell(row=i, column=5, value=sd).number_format = '0.0000'
        else:
            cl.cell(row=i, column=3, value="varies by daily units").font = Font(italic=True)
            cl.cell(row=i, column=4, value="varies by daily units").font = Font(italic=True)
    # Flag counts are live formulas over the Daily Data flag columns.
    cl["F4"] = f'=COUNTIFS(\'Daily Data\'!G$4:G${last},"before",\'Daily Data\'!L$4:L${last},"FLAG")'
    cl["G4"] = f'=COUNTIFS(\'Daily Data\'!G$4:G${last},"after",\'Daily Data\'!L$4:L${last},"FLAG")'
    cl["F5"] = f'=COUNTIFS(\'Daily Data\'!G$4:G${last},"before",\'Daily Data\'!N$4:N${last},"FLAG")'
    cl["G5"] = f'=COUNTIFS(\'Daily Data\'!G$4:G${last},"after",\'Daily Data\'!N$4:N${last},"FLAG")'
    cl["F6"] = f'=COUNTIFS(\'Daily Data\'!G$4:G${last},"before",\'Daily Data\'!M$4:M${last},"FLAG")'
    cl["G6"] = f'=COUNTIFS(\'Daily Data\'!G$4:G${last},"after",\'Daily Data\'!M$4:M${last},"FLAG")'
    cl["A8"] = ("p-chart limits for a day = p-bar +/- 3*SQRT(p-bar*(1-p-bar)/units that day). "
                "A FLAG means the day fell outside the before-period limits: in the BEFORE period "
                "that is a special cause to investigate; in the AFTER period, points below the lower "
                "limit are the improvement showing up.")
    cl["A8"].alignment = Alignment(wrap_text=True, vertical="top")
    cl.merge_cells("A8:G10")
    for col, w in zip("ABCDEFG", (34, 22, 22, 22, 14, 16, 16)):
        cl.column_dimensions[col].width = w

    # ---------- Daily Data ----------
    dd = wb.create_sheet("Daily Data")
    dd["A1"] = (f"Daily process data - Gujranwala Steel Works (SAMPLE), {len(rows)} days. "
                f"Columns H-K are live formulas. Period boundary: intervention {s['period']['intervention_date']}.")
    dd["A1"].font = TITLE_FONT
    header(dd, 3, ["Date", "Orders", "Units", "Cycle time (min/order)",
                   "Defective units", "Rework hours", "Period",
                   "Defect rate", "Daily cost (PKR)", "Counterfactual cost (PKR)",
                   "Saving (PKR)", "Cycle flag", "Defect flag", "Rework flag",
                   "Cost per order (PKR)"])
    for i, r in enumerate(rows, start=4):
        dd.cell(row=i, column=1, value=date.fromisoformat(r["date"])).number_format = "yyyy-mm-dd"
        dd.cell(row=i, column=2, value=r["orders"])
        dd.cell(row=i, column=3, value=r["units"])
        dd.cell(row=i, column=4, value=r["cycle_time_min"]).number_format = '0.0'
        dd.cell(row=i, column=5, value=r["defective_units"])
        dd.cell(row=i, column=6, value=r["rework_hours"]).number_format = '0.0'
        dd.cell(row=i, column=7, value=r["period"])
        dd.cell(row=i, column=8, value=f"=E{i}/C{i}").number_format = PCT
        dd.cell(row=i, column=9,
               value=f"=B{i}*D{i}/60*{LABOUR}+F{i}*{LABOUR}+E{i}*{DEFECT_COST}").number_format = MONEY2
        dd.cell(row=i, column=10,
               value=f"=IF(G{i}=\"after\",B{i}*'Control Limits'!B4/60*{LABOUR}"
                     f"+'Control Limits'!B5*{LABOUR}+C{i}*'Control Limits'!B6*{DEFECT_COST},I{i})").number_format = MONEY2
        dd.cell(row=i, column=11, value=f"=IF(G{i}=\"after\",J{i}-I{i},0)").number_format = MONEY2
        dd.cell(row=i, column=12,
               value=f"=IF(OR(D{i}>'Control Limits'!C4,D{i}<'Control Limits'!D4),\"FLAG\",\"\")")
        dd.cell(row=i, column=13,
               value=f"=IF(OR(H{i}>'Control Limits'!B6+3*SQRT('Control Limits'!B6*(1-'Control Limits'!B6)/C{i}),"
                     f"H{i}<MAX(0,'Control Limits'!B6-3*SQRT('Control Limits'!B6*(1-'Control Limits'!B6)/C{i}))),\"FLAG\",\"\")")
        dd.cell(row=i, column=14,
               value=f"=IF(OR(F{i}>'Control Limits'!C5,F{i}<'Control Limits'!D5),\"FLAG\",\"\")")
        dd.cell(row=i, column=15, value=f"=I{i}/B{i}").number_format = MONEY2
    dd.freeze_panes = "A4"
    for col, w in zip("ABCDEFGHIJKLMNO", (12, 9, 9, 14, 12, 11, 9, 11, 15, 17, 13, 10, 10, 10, 15)):
        dd.column_dimensions[col].width = w

    # ---------- Before-After ----------
    ba = wb.create_sheet("Before-After")
    ba["A1"] = "Before / after comparison - means are live AVERAGEIFS formulas; test results are computed in src/analysis.py"
    ba["A1"].font = TITLE_FONT
    header(ba, 3, ["Metric", f"Before mean ({n_before} days)", f"After mean ({n_after} days)",
                   "Change", "Test", "Statistic", "p-value", "Effect size (d)",
                   "Significant?", "Verdict"])
    tests = s["tests"]
    order = [("cycle_time_min", "Cycle time per order (min)", '0.00', 'D'),
             ("rework_hours", "Rework hours per day", '0.00', 'F'),
             ("defect_rate", "Defect rate (pooled)", PCT, 'H'),
             ("cost_per_order", "Cost per order (PKR)", MONEY2, 'O'),
             ("orders", "Orders per day", '0.00', 'B')]
    for i, (key, label, fmt, col) in enumerate(order, start=4):
        t = tests[key]
        ba.cell(row=i, column=1, value=label)
        if key == "defect_rate":
            # Pooled rate (total defective / total units), not the mean of
            # daily rates - this is the rate the z-test was run on.
            ba.cell(row=i, column=2,
                   value=f"=SUMIFS('Daily Data'!E$4:E${last},'Daily Data'!G$4:G${last},\"before\")"
                         f"/SUMIFS('Daily Data'!C$4:C${last},'Daily Data'!G$4:G${last},\"before\")").number_format = fmt
            ba.cell(row=i, column=3,
                   value=f"=SUMIFS('Daily Data'!E$4:E${last},'Daily Data'!G$4:G${last},\"after\")"
                         f"/SUMIFS('Daily Data'!C$4:C${last},'Daily Data'!G$4:G${last},\"after\")").number_format = fmt
        else:
            ba.cell(row=i, column=2,
                   value=f"=AVERAGEIFS('Daily Data'!{col}$4:{col}${last},'Daily Data'!G$4:G${last},\"before\")").number_format = fmt
            ba.cell(row=i, column=3,
                   value=f"=AVERAGEIFS('Daily Data'!{col}$4:{col}${last},'Daily Data'!G$4:G${last},\"after\")").number_format = fmt
        ba.cell(row=i, column=4, value=f"=(C{i}-B{i})/B{i}").number_format = '0.0%'
        ba.cell(row=i, column=5, value=t["test"])
        ba.cell(row=i, column=6, value=t["statistic"]).number_format = '0.00'
        ba.cell(row=i, column=7, value=t["p_value"]).number_format = '0.00E+00'
        ba.cell(row=i, column=8, value=t["effect_size"]).number_format = '0.00'
        ba.cell(row=i, column=9, value="YES" if t["significant"] else "NO").font = BOLD
        ba.cell(row=i, column=10, value=t["verdict"])
    ba["A10"] = ("Orders per day did NOT change significantly (p = 0.498): the plant was demand-capped, "
                 "so the improvement shows up as faster, cheaper, better orders - not more of them. "
                 "That non-result is reported, not hidden.")
    ba["A10"].alignment = Alignment(wrap_text=True, vertical="top")
    ba.merge_cells("A10:J12")
    for col, w in zip("ABCDEFGHIJ", (28, 20, 20, 10, 30, 11, 13, 13, 12, 34)):
        ba.column_dimensions[col].width = w

    # ---------- Savings Tracker ----------
    st = wb.create_sheet("Savings Tracker")
    st["A1"] = "Savings tracker (PKR) - monthly saving is a SUMIFS formula over Daily Data; payback = first month cumulative >= PKR 650,000"
    st["A1"].font = TITLE_FONT
    header(st, 3, ["Month", "Days", "After days", "Saving (PKR)",
                   "Cumulative saving (PKR)", "Payback reached?"])
    months = [(m["month"], int(m["month"][:4]), int(m["month"][5:7]))
              for m in s["savings"]["monthly"]]
    st_last = 3 + len(months)
    for i, (label, y, m) in enumerate(months, start=4):
        ny, nm = (y + 1, 1) if m == 12 else (y, m + 1)
        st.cell(row=i, column=1, value=label)
        st.cell(row=i, column=2,
               value=f"=COUNTIFS('Daily Data'!A$4:A${last},\">=\"&DATE({y},{m},1),'Daily Data'!A$4:A${last},\"<\"&DATE({ny},{nm},1))")
        st.cell(row=i, column=3,
               value=f"=COUNTIFS('Daily Data'!A$4:A${last},\">=\"&DATE({y},{m},1),'Daily Data'!A$4:A${last},\"<\"&DATE({ny},{nm},1),'Daily Data'!G$4:G${last},\"after\")")
        st.cell(row=i, column=4,
               value=f"=SUMIFS('Daily Data'!K$4:K${last},'Daily Data'!A$4:A${last},\">=\"&DATE({y},{m},1),'Daily Data'!A$4:A${last},\"<\"&DATE({ny},{nm},1))").number_format = MONEY
        st.cell(row=i, column=5, value=f"=SUM(D$4:D{i})").number_format = MONEY
        st.cell(row=i, column=6,
               value=f"=IF(E{i}>={INTERVENTION_COST},\"PAYBACK\",\"\")").font = BOLD
    st[f"A{st_last + 2}"] = f"Intervention cost (one-off, 15 Aug 2026): PKR {INTERVENTION_COST:,} - layout rebuild 420,000 + roller conveyor section 150,000 + training & checklists 80,000."
    st[f"A{st_last + 3}"] = "Saving per after-day = counterfactual cost (that day at before-period mean rates) minus actual cost. Before-period days save PKR 0 by definition."
    for col, w in zip("ABCDEF", (12, 8, 11, 16, 22, 16)):
        st.column_dimensions[col].width = w

    # ---------- Register ----------
    rg = wb.create_sheet("Register")
    rg["A1"] = "Improvement register - what changed, when, who owned it, what was expected vs what the data measured"
    rg["A1"].font = TITLE_FONT
    header(rg, 3, ["Change ID", "Date", "Change", "Owner", "Expected effect", "Measured effect"])
    for i, r in enumerate(reg, start=4):
        rg.cell(row=i, column=1, value=r["change_id"]).font = BOLD
        rg.cell(row=i, column=2, value=date.fromisoformat(r["date"])).number_format = "yyyy-mm-dd"
        rg.cell(row=i, column=3, value=r["change"])
        rg.cell(row=i, column=4, value=r["owner"])
        rg.cell(row=i, column=5, value=r["expected_effect"])
        rg.cell(row=i, column=6, value=meas.get(r["change_id"], "No separate effect measurable in this window"))
    rg.column_dimensions["C"].width = 60
    rg.column_dimensions["E"].width = 34
    rg.column_dimensions["F"].width = 60
    for col in "ABD":
        rg.column_dimensions[col].width = 18
    for row in range(4, 4 + len(reg)):
        rg.row_dimensions[row].height = 45
        for c in range(1, 7):
            rg.cell(row=row, column=c).alignment = Alignment(wrap_text=True, vertical="top")

    # ---------- Method ----------
    md = wb.create_sheet("Method")
    md["A1"] = "Method & assumptions (read this before quoting a number)"
    md["A1"].font = TITLE_FONT
    lines = [
        "Daily cost (PKR) = orders x cycle_time_min / 60 x 850 + rework_hours x 850 + defective_units x 120.",
        "Labour rate PKR 850/hour is a STATED assumption (blended labour + machine), not a measured cost - change it and the savings change.",
        "Defective unit cost PKR 120 is the stated scrap / replace cost per defective unit.",
        "Counterfactual cost for an AFTER day = that day's own orders and units priced at the BEFORE-period mean cycle time (47.91 min), mean rework hours (6.72) and pooled defect rate (4.17%). Saving = counterfactual - actual.",
        "Control limits come from the BEFORE period only and are never recomputed on after data - that is what makes the shift visible.",
        "Tests: Welch two-sample t-test for cycle time, rework hours, cost per order and orders/day; two-proportion z-test (pooled) for the defect rate. Significance at p < 0.05.",
        "Payback month = first month whose cumulative saving reaches the PKR 650,000 intervention cost (September 2026).",
        "SAMPLE data: Gujranwala Steel Works is fictional; the 150 days are generated (seed 40). The method is real - run it on a real plant's daily file the same way.",
    ]
    for i, line in enumerate(lines, start=3):
        c = md.cell(row=i, column=1, value=f"{i - 2}. {line}")
        c.alignment = Alignment(wrap_text=True, vertical="top")
        md.merge_cells(start_row=i, start_column=1, end_row=i, end_column=6)
        md.row_dimensions[i].height = 30
    md.column_dimensions["A"].width = 150

    # ---------- Summary (last: references everything) ----------
    sm = wb.create_sheet("Summary", 0)
    sm["A1"] = "P40 - Continuous Improvement Analytics Pack (SAMPLE)"
    sm["A1"].font = TITLE_FONT
    sm["A2"] = "Gujranwala Steel Works (fictional) - order fulfilment, 1 Jun - 28 Oct 2026 (150 days). Intervention 15 Aug 2026: packing-station layout rebuild + pick-pack checklist + rework bench."
    sm["A2"].alignment = Alignment(wrap_text=True, vertical="top")
    sm.merge_cells("A2:F3")
    header(sm, 5, ["Headline", "Value", "Unit / note", "", "", ""])
    kpis = [
        (f"Total saving ({n_after} after-days)", f"='Savings Tracker'!E{st_last}", MONEY, "PKR, vs counterfactual at before rates"),
        ("Saving per after-day", f"=B6/{n_after}", MONEY2, "PKR per day"),
        ("Payback month", f"=INDEX('Savings Tracker'!A4:A{st_last},MATCH(\"PAYBACK\",'Savings Tracker'!F4:F{st_last},0))", None, "first month cumulative >= PKR 650,000"),
        ("Cycle time: before -> after", "=TEXT('Before-After'!B4,\"0.0\")&\" -> \"&TEXT('Before-After'!C4,\"0.0\")", None, "min per order"),
        ("Cycle time change", "='Before-After'!D4", '0.0%', "Welch t-test p = 1.09e-30"),
        ("Defect rate: before -> after", "=TEXT('Before-After'!B6,\"0.00%\")&\" -> \"&TEXT('Before-After'!C6,\"0.00%\")", None, "pooled, z-test p = 8.59e-110"),
        ("Rework: before -> after", "=TEXT('Before-After'!B5,\"0.0\")&\" -> \"&TEXT('Before-After'!C5,\"0.0\")", None, "hrs/day, p = 1.30e-50"),
        ("Cost per order: before -> after", "=TEXT('Before-After'!B7,\"#,##0\")&\" -> \"&TEXT('Before-After'!C7,\"#,##0\")", None, "PKR, p = 4.96e-37"),
        ("Orders/day: before -> after", "=TEXT('Before-After'!B8,\"0.0\")&\" -> \"&TEXT('Before-After'!C8,\"0.0\")", None, "NOT significant (p = 0.498) - demand-capped"),
        ("Best after day (lowest cycle time)", f"=_xlfn.MINIFS('Daily Data'!D$4:D${last},'Daily Data'!G$4:G${last},\"after\")", '0.0', "min per order"),
        ("Worst after day (highest cycle time)", f"=_xlfn.MAXIFS('Daily Data'!D$4:D${last},'Daily Data'!G$4:G${last},\"after\")", '0.0', "min per order"),
        (f"Average cycle time, all {len(rows)} days", f"=_xlfn.AGGREGATE(1,6,'Daily Data'!D$4:D${last})", '0.00', "min per order (AVERAGE ignoring errors)"),
    ]
    for i, (label, formula, fmt, note) in enumerate(kpis, start=6):
        sm.cell(row=i, column=1, value=label).font = BOLD
        c = sm.cell(row=i, column=2, value=formula)
        if fmt:
            c.number_format = fmt
        sm.cell(row=i, column=3, value=note)
    sm["A19"] = "Verdict: YES, the improvement worked - and the money proves it. Cycle time down 19.5%, defect rate halved, rework down 52.4%, cost per order down 21.7%, all statistically significant. Total saving PKR 2,513,784 in 75 days against a PKR 650,000 intervention cost - paid back in September 2026, the second month. The one honest exception: orders per day did not rise (p = 0.498), because demand, not the line, caps volume."
    sm["A19"].alignment = Alignment(wrap_text=True, vertical="top")
    sm.merge_cells("A19:F22")
    sm.column_dimensions["A"].width = 38
    sm.column_dimensions["B"].width = 22
    sm.column_dimensions["C"].width = 52
    sm.column_dimensions["D"].width = 12
    sm.column_dimensions["E"].width = 12
    sm.column_dimensions["F"].width = 12

    wb.save(OUT)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
