#!/usr/bin/env python3
"""Build the P40 before/after report PDF (3 pages) from ci_summary.json.

Page 1: question, verdict, headline numbers, before/after test table.
Page 2: the 4 charts (control chart, p-chart, distributions, savings).
Page 3: improvement register (expected vs measured), savings by month,
        method, assumptions and honest limits.

Run: python3 src/build_report.py   (after src/build_charts.py)
Output: outputs/ci_report_SAMPLE.pdf
"""
import json
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (Image, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle, PageBreak)

ROOT = Path(__file__).resolve().parents[1]
SUMMARY = ROOT / "outputs" / "ci_summary.json"
OUT = ROOT / "outputs" / "ci_report_SAMPLE.pdf"

styles = getSampleStyleSheet()
H1 = styles["Heading1"]
H2 = styles["Heading2"]
BODY = styles["BodyText"]
SMALL = styles["BodyText"]
SMALL.fontSize = 9
SMALL.leading = 12


def table(data, widths, header=True):
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    cmds = [("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4)]
    if header:
        cmds += [("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F4E79")),
                 ("TEXTCOLOR", (0, 0), (-1, 0), colors.white)]
    t.setStyle(TableStyle(cmds))
    return t


def p(text, style=BODY):
    return Paragraph(text, style)


def main():
    s = json.loads(SUMMARY.read_text())
    t = s["tests"]
    sv = s["savings"]
    doc = SimpleDocTemplate(str(OUT), pagesize=A4,
                            topMargin=16 * mm, bottomMargin=16 * mm,
                            leftMargin=16 * mm, rightMargin=16 * mm,
                            title="P40 - Continuous Improvement Analytics Pack (SAMPLE)",
                            author="Muhammad Hashir")
    story = []
    story.append(p("Continuous Improvement Analytics Pack", H1))
    story.append(p("Did the improvement actually work - in money? "
                   "Gujranwala Steel Works (SAMPLE), order fulfilment, "
                   f"{s['period']['start']} - {s['period']['end']} "
                   f"({s['period']['days']} days)", styles["Heading3"]))
    story.append(p("<b>Intervention, 15 Aug 2026:</b> packing-station layout rebuild "
                   "(straight line to U-shape) + pick-pack checklist with photo standard "
                   "+ dedicated rework bench. One-off cost PKR 650,000. "
                   f"{s['period']['before_days']} days before, "
                   f"{s['period']['after_days']} days after."))
    story.append(Spacer(1, 4 * mm))
    story.append(p(
        f"<b>Verdict:</b> cycle time {t['cycle_time_min']['change_pct']:.1f}%, "
        f"defect rate {t['defect_rate']['before_mean']:.2%} to "
        f"{t['defect_rate']['after_mean']:.2%}, rework "
        f"{t['rework_hours']['change_pct']:.1f}%, cost per order "
        f"{t['cost_per_order']['change_pct']:.1f}%. Total saving "
        f"<b>PKR {sv['total_pkr']:,.0f}</b> in {sv['after_days']} "
        f"after-days (PKR {sv['per_after_day_pkr']:,.0f} per day) "
        f"against a PKR {sv['intervention_cost_pkr']:,} intervention "
        f"cost: payback month <b>{sv['payback_month'] or 'not reached'}</b>. "
        f"Net saving after the intervention cost: "
        f"PKR {sv['total_pkr'] - sv['intervention_cost_pkr']:,.0f}.", BODY))
    story.append(p(
        f"Orders per day: {t['orders']['before_mean']:.1f} to "
        f"{t['orders']['after_mean']:.1f} "
        f"(p = {t['orders']['p_value']:.3g}) — "
        f"{t['orders']['verdict'].lower()}.", BODY))
    story.append(Spacer(1, 4 * mm))
    story.append(p("Before / after - the tests", H2))
    rows = [["Metric", "Before", "After", "Change", "Test", "p-value", "Verdict"]]
    fmt = {"cycle_time_min": ("{:.1f} min", "{:.1f} min"),
           "rework_hours": ("{:.1f} hrs", "{:.1f} hrs"),
           "defect_rate": ("{:.2%}", "{:.2%}"),
           "cost_per_order": ("PKR {:.0f}", "PKR {:.0f}"),
           "orders": ("{:.1f} / day", "{:.1f} / day")}
    for key in ("cycle_time_min", "rework_hours", "defect_rate",
                "cost_per_order", "orders"):
        tt = t[key]
        fb, fa = fmt[key]
        rows.append([tt["label"], fb.format(tt["before_mean"]),
                     fa.format(tt["after_mean"]),
                     f"{tt['change_pct']:+.1f}%", tt["test"],
                     f"{tt['p_value']:.2g}", tt["verdict"]])
    story.append(table(rows, [42 * mm, 22 * mm, 22 * mm, 16 * mm, 38 * mm, 18 * mm, 32 * mm]))
    story.append(Spacer(1, 3 * mm))
    story.append(p("Control limits are computed from the BEFORE period only and never "
                   "recomputed on after data - that is what makes the shift visible. "
                   f"Cycle-time limits: centre {s['control_limits']['cycle_time_min']['centre']:.2f}, UCL {s['control_limits']['cycle_time_min']['ucl']:.2f}, LCL {s['control_limits']['cycle_time_min']['lcl']:.2f} min. "
                   f"Defect p-bar {s['control_limits']['defect_rate']['centre']:.2%}. Before the intervention, "
                   f"outside-limit days before: cycle "
                   f"{len(s['special_cause_flags']['cycle_time_min']['before'])}, "
                   f"defect {len(s['special_cause_flags']['defect_rate']['before'])}, "
                   f"rework {len(s['special_cause_flags']['rework_hours']['before'])}. "
                   f"After: {len(s['special_cause_flags']['cycle_time_min']['after'])} cycle-time, "
                   f"{len(s['special_cause_flags']['defect_rate']['after'])} defect-rate and "
                   f"{len(s['special_cause_flags']['rework_hours']['after'])} rework days "
                   f"fell outside their limits; longest run below centre after: "
                   f"{s['longest_below_centre_run_after']['cycle_time_min']} days (cycle), "
                   f"{s['longest_below_centre_run_after']['rework_hours']} (rework), "
                   f"{s['longest_below_centre_run_after']['defect_rate']} (defect rate).", BODY))
    story.append(p("How the money is counted: each after-day is priced twice - what it "
                   "actually cost, and what it would have cost at before-period mean rates "
                   f"({s['control_limits']['cycle_time_min']['centre']:.2f} min, "
                   f"{s['control_limits']['rework_hours']['centre']:.2f} rework hours, "
                   f"{s['control_limits']['defect_rate']['centre']:.2%} defects) "
                   f"on that day's own volume. "
                   "Saving = counterfactual minus actual. Labour PKR 850/hour and defective "
                   "unit PKR 120 are stated assumptions, not measured costs.", BODY))
    story.append(PageBreak())

    story.append(p("The evidence in pictures", H1))
    grid = []
    cells = []
    for img, cap in (
            ("control_chart_cycle_time.png",
             "Control chart, cycle time: the whole after-period sits below the old centre line."),
            ("p_chart_defect_rate.png",
             "p-chart, defect rate: after-period days fall below the old lower limit."),
            ("before_after_distributions.png",
             "Cycle-time distributions: the after curve moved left and narrowed."),
            ("cumulative_savings.png",
             "Monthly savings and cumulative payback (see table, page 3).")):
        cells.append([Image(str(ROOT / "outputs" / img), width=86 * mm, height=36 * mm),
                      p(cap, SMALL)])
    grid.append(cells[0:2])
    grid.append(cells[2:4])
    gt = Table(grid, colWidths=[89 * mm, 89 * mm])
    gt.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                            ("LEFTPADDING", (0, 0), (-1, -1), 2),
                            ("RIGHTPADDING", (0, 0), (-1, -1), 2)]))
    story.append(gt)
    story.append(PageBreak())

    story.append(p("Improvement register - expected vs measured", H1))
    reg_rows = [["ID", "Date", "Change", "Expected", "Measured"]]
    import sqlite3
    con = sqlite3.connect(ROOT / "data" / "processed" / "ci_analytics.db")
    for cid, d, ch, ow, exp in con.execute(
            "SELECT * FROM dim_register ORDER BY change_id"):
        meas = con.execute(
            "SELECT measured_effect FROM mart_register_measured WHERE change_id=?",
            (cid,)).fetchone()
        meas = meas[0] if meas else "No separate effect measurable"
        reg_rows.append([cid, d, ch, exp, meas])
    con.close()
    story.append(table(reg_rows, [12 * mm, 20 * mm, 52 * mm, 48 * mm, 58 * mm]))
    story.append(Spacer(1, 4 * mm))
    story.append(p("Savings by month", H2))
    mrows = [["Month", "Days", "After days", "Saving (PKR)", "Cumulative (PKR)", "Payback?"]]
    for m in sv["monthly"]:
        mrows.append([m["month"], str(m["days"]), str(m["after_days"]),
                      f"{m['saving']:,.0f}", f"{m['cumulative_saving']:,.0f}",
                      "YES" if m["payback_reached"] else ""])
    story.append(table(mrows, [28 * mm, 18 * mm, 24 * mm, 38 * mm, 42 * mm, 40 * mm]))
    story.append(Spacer(1, 4 * mm))
    story.append(p("Method, assumptions and honest limits", H2))
    for line in [
        "Daily cost = orders x cycle_time_min / 60 x PKR 850 + rework_hours x PKR 850 + defective_units x PKR 120.",
        "Tests: Welch two-sample t-test (cycle, rework, cost per order, orders/day); two-proportion z-test, pooled (defect rate). Significance at p &lt; 0.05. Effect sizes (Cohen's d): cycle -2.40, rework -3.84, cost per order -2.81, orders/day +0.11.",
        "The counterfactual assumes the before-period rates would have held without the intervention. If demand mix or steel prices moved in the same window, part of the saving belongs to them - the pack does not separate that.",
        "CI-04 (huddles) and CI-05 (weekly reviews) have no separately measurable effect in this window: their value is holding the gains, and the Sep-Oct numbers (cycle 38.3 vs Aug 39.3 min) show the gains held.",
        "Two raw rows were rejected by the loader (duplicate 2026-07-19, impossible rework -2.0 hrs on 2026-09-22); the fact table holds exactly the 150 clean days.",
        "SAMPLE: Gujranwala Steel Works is fictional and the 150 days are generated (seed 40). The method is real - run it on a real plant's daily file the same way (see docs/method.md).",
    ]:
        story.append(p("&bull; " + line, BODY))
    doc.build(story)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
