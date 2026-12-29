# Scope Link speaker load

## Four 8 Ω parts · FB-543 · December 28, 2026

Owner — Bench engineering. The owner chose four 8 Ω resistors. The latest [fit and cost review](four-part.html) takes priority over the earlier 12-part and relay cost studies below.

Inputs — [Supplier evidence and allowances](four-part.csv), the Mable case drawing, Taobao heat sink listing, 200 W target and the manual selection requirement. Process — Screen case clearance, fixed-power sharing, selector faults, airflow and cost. This is a parts review. Assembly requires separate engineering work.

Outputs — Run `python3 -B four_check.py` for the model. Run `python3 -B four_cost.py` to check published rows. After editing the CSV run it with `--sync` to refresh the marked price table. Recheck summary numbers and source links. The HTML owns the interactive display. The CSV owns the prices.

Human check — Match the actual flat surface to the case and verify the fin direction. Confirm branch currents, hot spots, independent shutdown and delivered CNY prices. No power rating or order is approved.

## Earlier studies
Owner — Renegade bench engineering. This folder owns the proposed mono audio load. It has no authority to actuate a device.
Inputs — FB-523, the [review plan](../../plans/speaker-load-usb/final.md), equipment records, vendor limits and project examples.
Process — Compare a complete unit with a resistor bank. Check current, heat, fault states, control sequence and purchase cost offline.
Outputs — [Engineering report](index.html), [connection concept](banks.svg), [purchase estimate](parts.csv) and [offline checks](verify.py).
Human check — Trace the fixed bank with no power. Confirm USB cannot change resistance during use. Read measured resistance at the unplugged amplifier end before a connection. Hold release until independent electrical, thermal and fault tests pass.

## Scope and checks
This design compares the FB-523/524 setup-only USB selector with passive loads. Keep the later individual-load study separate. The owner has not approved a build.
Run `python3 -B verify.py` for calculations and prices. Run `python3 -B faults.py` for single-open comparisons. Run `python3 -B selection.py` for the offline command model. The HTML preview shows nominal values only. No transport, power permission or live status exists here.

## Manual selection and USB reporting

Use [owner feedback](../../brain/feedback/events.json) FB-525 through FB-535 and FB-538 with the [Loop A plan](../../plans/dummy-load-loop-a/CONTEXT.md). Retain [initial comparison](individual.html) for the earlier candidates. Run `python3 -B individual.py` for the four manual arrangements. Read [the current proposal](monitor.html) for the selected comparison, open costs and unverified hardware limits. Confirm that loss of USB leaves the passive load and cooling intact. Confirm source shutdown independently before amplifier use.

FB-539. Use the [manual cost comparison](manual-budget.html) for the two-fan estimate. Replace the resistor and protection allowances with delivered quotes when available.

FB-540 through FB-542. See the [video and China market comparison](build-comparison.html). Run `python3 -B video_loads.py` to check both video circuits and the proposed 16 Ω extension. Trace the two 4 Ω groups in series. Verify each group stays separate from the case and USB. Keep the fixed 8 Ω idea separate from the three-setting requirement.
