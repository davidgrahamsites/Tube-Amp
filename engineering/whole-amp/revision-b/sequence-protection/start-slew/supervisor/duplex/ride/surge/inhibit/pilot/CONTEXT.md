# FB-512 AC pilot power

## Inputs
The supervisor reviewer owns this independent AC start trial. Read [the trip study](../index.html), its [timing evidence](../evidence/limits.json), the earlier [rectifier](../../rectifier.py) and the supplier references in [this report](index.html). Keep all shared boards and records unchanged.

## Process
[bootstrap.py](bootstrap.py) owns the pilot load, inrush and reset cases. [verify.py](verify.py) checks the limits, source digests and results. Run locally with Python 3 and NumPy. Allow about 30 seconds.

    python3 -B verify.py --check

Use --save only to replace the numerical record intentionally.

## Outputs
Read [the study](index.html) and [the results](evidence/pilot.json). This is a control and thermal calculation. It gives no authority for purchase, wiring or power.

## Human check
Check the 220 V result at the original 30 A²s trip. Confirm that both electronic paths remain inhibited on cold power until an explicit reset. Keep the AC pilot outside its own switched path.
