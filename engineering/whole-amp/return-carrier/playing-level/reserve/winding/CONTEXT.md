# Winding sensitivity at T05-K

The return circuit reviewer owns the conditional Mable gain model for FB-487. Use it to judge how much the fitted timing bank and cold gain setting depend on a winding assumption. Keep the rest of the reserve study independent.

## Inputs

Use the [sealed K binding](../../../feedback-response/CONTEXT.md), [loaded B1 fixture](../../loaded.py), [two pulse records](../../recovery/evidence/CONTEXT.md) and the [original limits](../../bench.py). The [separate probe sweep](../../../../../scope-link/evidence/2026-12-27-mable/input-sweep/index.html) and [level checks](../../../../../scope-link/evidence/2026-12-27-mable/output-levels/index.html) describe the loose transformer. Reserve calculations use [the earlier travel limits](../../../../revision-b/filter-hot.html#travel).

## Process

Use the system Python with assertions enabled. Run from here on one CPU lane. Leave Scope Link and the shared model cache alone. The scripts use local ngspice and no instrument interface. Use the short check to inspect stored evidence.

```sh
/usr/bin/python3 -B study.py --check
```

Use this sequence for the complete numerical replay. Allow several minutes per switched run. Stop on an error. Use --save instead of --check on each transient, then --save instead of --replay on the study only to replace the current results after an input change.

```sh
set -e
for mode in switched average
do
  for load in heavier lighter
  do
    nice -n 5 /usr/bin/python3 -B transient.py "$load" "$mode" --check
  done
done
nice -n 5 /usr/bin/python3 -B study.py --replay
```

- loose.py checks the two probe configurations against the stored readings. It holds the generator setting fixed.
- network.py applies the same turns ratio to Eturns and Fload. It fits RV901 cold and holds it through drift. Its 12 comparisons use both effective bank totals, two load endpoints and three gain settings.
- balance.py uses the two 780 pF switching records to estimate the 20 kHz margins from the AC gain. It brackets one conditional bank total between 740 and 780 pF.
- transient.py reuses the complete circuit from the parent study. It runs the two switching and two averaged cases at the conditional bank total only.
- study.py checks receipt identities, gain, adjustment range, pulse windows and the limits of the estimates. It owns the summary.

## Outputs

Read [the report](index.html) and [the evidence map](evidence/CONTEXT.md). Keep this case separate from the parent study. The 5.76 kΩ B1 resistor stays in all circuit simulations. The 6.19 and 6.80 kΩ comparisons here are arithmetic.

## Human check

Compare the voltage at the loaded low winding with the separate measured output. Confirm the trial model misses the measured low-side input at 20 kHz. Verify the two changes to the ideal transformer are reciprocal. Inspect the smallest cycle margin and the wiper reserve. Require calibrated winding evidence and installed response before selecting any part. No hardware authorization follows.
