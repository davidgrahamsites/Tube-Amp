# Return protection evidence

## Inputs
Use the sealed F carrier, project part readings and the trial limits in the parent module.

## Process
Keep the numeric replay offline. Store supplier readings separately from model results. Never treat a public price as a quote.

## Outputs
Read [the public component records](offers.json) and [the calculated results](limits.json) with the [study](../index.html).

## Human check
Match each listed supplier code to its manufacturer suffix. Check that every trial retains the hardware and order holds.

## Record boundaries
`limits.json` contains source digests relative to `engineering/whole-amp`, the separate VP and VA budgets, charge and overlap tests, calibration comparisons and resistor-fit extrema. `selection.summary` uses independent directional stress cases. `alternate.rows` records the two limiting directions on each board and shunt land assumption. Case counts exclude the separate package and unequal-input screens.

`offers.json` keeps 16 model names, Chinese public item URLs, exact codes, UTC readings, stock fields, package fields, display prices and hashes. These readings cannot establish checkout terms. The [parent](../CONTEXT.md) controls the calculation replay. Do not replace these files with hardware logs.

## Follow-up tables
The [control receipt](logic.json) records the digital margins, transient assumptions, hold times, diode checks and regulator sensitivities. [Control listings](logic_offers.json) and [LED regulator listings](led_offers.json) keep separate public evidence.

Use the same key in [feed.csv](feed.csv), [feed-series.csv](feed-series.csv) and the [F load record](../../../return-carrier/revision-f/analysis/evidence/board-loads.json). Each row identifies one saved load. The first table has 576 rows and 12 regulated feed estimates per row. The second has 576 rows and 36 estimates per row.

- J2_145, J2_150 and J2_154 refer to 14.5, 15.0 and 15.4 V at the local carrier feed before D1. This is the RAW node in this circuit. B1 CTRL_RAW is the unregulated supply upstream of U6.
- drop_0 and drop_9 indicate zero and 0.9 V from J2 to VP. off and on identify the unused right channel. The trailing mA field is the entire steady J2 estimate. Deduct the existing 59.600421 mA return allowance once to calculate the U6 change.
- The original feed table retains the U1, control, bulk and divider contributions from the sealed board before replacement. The field_W column keeps the residual switching, load and copper power. The unmodeled_W_inside value already contributes to field_W. Do not add it again.
- The series table prefixes are reference, reduced and local. Use the reference case for the original command capacitance and highest logic margin. The local case requires a shorter J4 connection. Keep failed cases.
- In the control receipt, held_feed_U6 and held_feed_U6_series use the original, +30 and +35 mA fixed inputs separately. Their hottest total and largest incremental loss can occur on different rows. They do not predict a new raw voltage, heat distribution or junction temperature.
