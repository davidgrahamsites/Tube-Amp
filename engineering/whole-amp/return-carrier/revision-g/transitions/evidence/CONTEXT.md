# T05-G calculation receipts

## Inputs
The [local calculation](../CONTEXT.md) reads the frozen two-timer, held-rail and input records. The board comparison is a separate live check. The board file hash does not select the numerical baseline.

## Process
Run ../study.py --check to reconstruct all cases in memory. Use --write to replace the same local products after a reviewed calculation change. The source is a prescribed J2 waveform. It has no active model of U6, U5, U12 or the bridge chip.

## Outputs
e96-parts.json preserves six public listing checks. e96.csv and drift.csv separate nominal options from temperature and tolerance. summary.json lists input digests, controls and extrema. cold.csv lists rail starts and current. led.csv compares five networks over four spreads. limits.csv lists static current. stopped.csv compares conditional reverse and hot loads. loss.csv lists the 3 A windows. refill.csv and analog.csv track repeated outages. reclose.csv tests recovery against assumed loop resistance.

## Human check
Check that the 100 µs calculation uses 792 µF and 3 A plus LED and reverse terms. Check that a blank peak for a source step means an unbounded C30 impulse. A blank ready time means insufficient transfer. A blank failure count means the calculation survived 100 repetitions, with no durability claim.
