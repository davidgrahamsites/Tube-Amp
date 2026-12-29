# EL34 review evidence

## Inputs
Use the [review contract](../CONTEXT.md) and the two B1 heat windows for each saved case.

## Process
Run [assess.py](../assess.py) from the parent folder. Replace the current additions in place. Keep previous B1 profiles, independent fault studies and supplier sheets at their original paths.

## Outputs
[Review data](review.json) is the frozen first 15 cases. Its digest is checked before each update. Its source hashes identify the earlier calculation. [Current data](current.json) supplies the new source hashes, four additional rows, combined summary and time-step changes. Read both profile dictionaries together. The 19 profiles include 38 pairs of tube readings.

[Synchronized trace data](terminals.json) records the Drive capture identity and the reduced results. The two original 100 ms windows, steering balance, product checks and timing calculations stay separate. The main comparison uses 0.700 to 0.900 s. Full-record timing includes the saved lead-in. Times use seconds unless a suffix specifies another unit. An excess integral uses joules for power and coulombs for current. Display samples belong only to the chart.

In [current data](current.json), `power_paths` covers every warm profile at both saved times. The supply estimates include the downstream branches. Read each boundary separately. Check `rail_checks` for current and heat maxima. The `home_load` section compares the original 26 W fixture and 24-resistor bank against the external load power. Its fault cases hold total power fixed unless the key specifies fixed voltage.

Use `comparisons.branch` in the frozen data for the [independent pin 4 study](../pin4.html). Use `branch` in the current data for the comparison with added cases. Check the proposed static error budget and the startup counterexample separately. The scheduled contacts do not include both individual screen pins.

Use `half_clean` for both 100 ms intervals at each of the three input settings. Each entry compares total external load power, plate power, corrected screen power and feed resistor power with the matching full Clean run. The percentages use the total value for both tubes or both resistors. The extra `same_grid_windows` comparison exists only at 220 V. Only 220 V Drive has the synchronized terminal capture.

## Human check
Compare the V6 terminal power and R42 heat at 220 V in Drive with the two separate values in [the report](../index.html). Check source identity before comparing a new run.
