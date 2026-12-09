# P40 — Package Note (Fiverr-ready)

**Gig title:** I will prove your process improvement actually worked — control charts, before/after tests and savings in money

**What the client gets:** a before/after measurement pack for one
improvement, not another dashboard: control charts (X-chart and
p-chart) with limits computed from the before period only, so the
shift is visible instead of argued; a proper before/after comparison
with statistical tests (Welch t-test, two-proportion z-test, p-values
and effect sizes, including an honest report when a metric did NOT
improve); an improvement register tying each change to its measured
effect; a savings tracker in money (counterfactual cost vs actual
cost, monthly and cumulative, with the payback month); a live-formula
Excel workbook (Summary + Daily Data + Control Limits + Before-After
+ Savings Tracker + Register + Method); a 3-page client-facing
report PDF with the 4 charts; a run-book (method.md + PDF) so the
client's own team can repeat the measurement on the next change;
and data-quality checks as code that re-prove the whole pack from
the raw files. Delivered as a GitHub repo they can re-run on their
own daily file.

**Honest note (in the repo, stated plainly):** this is a sample
delivery on synthetic data — a fictional steel-fastener plant in
Gujranwala, 150 days (1 Jun – 28 Oct 2026), intervention 15 Aug
2026 (packing-station layout rebuild + pick-pack checklist +
rework bench, PKR 650,000). The skill and the method are real, the
business is not. The sample proves the improvement worked: cycle
time 47.91 → 38.55 min (−19.5%, p = 1.09e-30), defect rate 4.17% →
2.05% (−50.8%, p = 8.59e-110), rework 6.72 → 3.20 hrs/day (−52.4%,
p = 1.30e-50), cost per order PKR 727.32 → 569.25 (−21.7%,
p = 4.96e-37), total saving PKR 2,513,784 in 75 after-days, paid
back in September 2026. It also proves the pack reports what did
NOT improve: orders per day 210.2 → 212.3, p = 0.498 — not
significant, because the plant is demand-capped. The 2 planted
defects in the sample (a duplicate day, an impossible rework value)
were set on purpose so the load rules could be proven: both were
rejected and logged, and the fact table holds exactly the 150 clean
days. Labour (PKR 850/hour) and defective-unit cost (PKR 120) are
stated assumptions, not measured costs.

## Tiers (Hashir's band)

| Tier | Price | Delivery | Includes |
|---|---|---|---|
| Basic | $20 | 2 days | The before/after comparison for one improvement: before/after means, the statistical tests with p-values and a plain-English verdict, and the improvement register (expected vs measured) — so the client knows whether the change worked before any money is counted |
| Standard | $65 | 4 days | Everything in Basic + the control charts (X-chart + p-chart, limits from the before period, special-cause flags), the savings tracker in money (counterfactual vs actual, monthly + cumulative, payback month), the live-formula Excel workbook, the 4 charts, the 3-page report PDF, and the data-quality checks as code |
| Premium | $140 | 6 days | Everything in Standard + a worked run on the client's own daily file with the report and workbook rebuilt from their data, the run-book (method.md + PDF) so their team can repeat the measurement on the next change, and 1 revision round |

**What's NOT included:** the client's data itself (this service
measures from the daily file they share — 60+ days before and 30+
days after the change is enough to start); a live dashboard or
scheduled refresh (this pack is the measurement of one change — the
companion service, P26, is the ongoing ops-efficiency dashboard);
a recommendation on WHAT to change next (that is a separate
process-improvement engagement — this pack proves whether the change
already made worked).

**Delivery time note:** counts from the day the client shares their
daily process file (date, orders, units, cycle time, defective units,
rework hours), the intervention date and cost, and the register of
what changed — not from order placement. A change with fewer than
30 after-days can be measured, but the tests are weaker and the pack
says so plainly.

**Proof this service works:** this repo's SAMPLE — 150 days, 75
before / 75 after, zero out-of-control days in the baseline, 17
cycle-time days, 48 defect-rate days and 55 rework days below their
lower limits after the change, longest runs below the centre line
56 / 75 / 75 days; every test recomputed from the raw file; a
verified 3-page report PDF; a workbook whose formulas were
recalculated in LibreOffice with zero error values (including the
_xlfn. MINIFS/MAXIFS/AGGREGATE lookups); and a full verification
suite passing.
