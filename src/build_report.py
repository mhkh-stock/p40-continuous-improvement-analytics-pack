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
                   "1 Jun - 28 Oct 2026 (150 days)", styles["Heading3"]))
    story.append(p("<b>Intervention, 15 Aug 2026:</b> packing-station layout rebuild "
                   "(straight line to U-shape) + pick-pack checklist with photo standard "
                   "+ dedicated rework bench. One-off cost PKR 650,000. "
                   "75 days before, 75 days after."))
    story.append(Spacer(1, 4 * mm))
    story.append(p("<b>Verdict: YES - and the money proves it.</b> Cycle time down 19.5%, "
                   "defect rate halved (4.17% to 2.05%), rework down 52.4%, cost per order "
                   "down 21.7% - every one statistically significant. Total saving "
                   "<b>PKR 2,513,784</b> in 75 after-days (PKR 33,517 per day) against a "
                   "PKR 650,000 intervention cost: paid back in <b>September 2026</b>, the "
                   "second month. Net saving after the intervention cost: PKR 1,863,784.", BODY))
    story.append(p("The one honest exception: orders per day did <b>not</b> rise "
                   "(210.2 to 212.3, p = 0.498). The plant is demand-capped, so the "
                   "improvement shows up as faster, cheaper, better orders - not more of them.", BODY))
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
                   "Cycle-time limits: centre 47.91, UCL 59.94, LCL 35.89 min. "
                   "Defect p-bar 4.17%. Before the intervention, <b>zero</b> days fell "
                   "outside the limits on any chart - the baseline was stable, so the "
                   "after-period shift is the intervention, not noise. After: 17 cycle-time "
                   "days, 48 defect-rate days and 55 rework days fell below their lower "
                   "limits, and the longest run below the centre line was 56 days (cycle), "
                   "75 days (rework) and 75 days (defect rate) - a sustained shift, not a blip.", BODY))
    story.append(p("How the money is counted: each after-day is priced twice - what it "
                   "actually cost, and what it would have cost at before-period mean rates "
                   "(47.91 min, 6.72 rework hours, 4.17% defects) on that day's own volume. "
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
             "Savings: Aug (17 after-days) PKR 538,982; Sep PKR 1,105,470 - payback; Oct PKR 869,332.")):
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
            (cid,)).fetchone()[0]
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
