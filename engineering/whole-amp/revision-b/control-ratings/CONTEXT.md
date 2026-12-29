# T05-B control resistor ratings

The control reviewer owns this offline comparison. The board owner retains design, procurement and release decisions. Keep T05-A and T05-B sealed. Keep purchase, fabrication, connection and power on hold.

## Inputs

Read [the control trial](../control-margin/results.json), [sealed B intent](../../return-carrier/revision-b/evidence/intent.json), [current assignments](../../return-carrier/revision-b/analysis/evidence/board-loads.json) and [four saved restricted grids](../../return-carrier/revision-b/analysis/evidence/). Read the [mainland offers](../bridge-support/offers.json), [signal parts](../return-duration/resistors.json) and the manufacturer pages linked in [the report](index.html). The linked Chinese PTFR-C16003-V8 drawing has SHA-256 ce6a100ade2073ba8416627461be900b0efb807a330bea476227f7f9128a7ec8. No local data sheet is required.

## Process

Run the checks here. Use the existing cache interpreter with Shapely and sexpdata. They read local data. They launch no device or circuit job.

```sh
P=/Users/appleadmin/Library/Caches/RenegadeEngineering/current/thermal313/bin/python3
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
nice -n 18 "$P" -B alternate.py
nice -n 18 "$P" -B record.py
nice -n 18 "$P" -B test_ratings.py
```

[ratings.py](ratings.py) calculates branch stress, derating and the fixed board sensitivity. [lands.py](lands.py) checks rectangular land envelopes on the sealed board in memory. [record.py](record.py) verifies source identity and joins these results. Add `--save` to replace [results.json](results.json) only after reviewing any changed input. [alternate.py](alternate.py) owns [the dated public listing](alternate.json). Its optional `--refresh` requires a new price and date review. It is outside the offline check.

## Outputs

Use [index.html](index.html) for the decision and [results.json](results.json) for source hashes, part identities, fitted loads, temperatures, positions and clearances. The saved board heat applies only at 15 V on the existing lands.

## Human check

Compare the printed PTFR page 2 dimensions to R3 and R13. Locate pad 1 by its net. Confirm that the component origin stays fixed when the centers move. Read the 15 V pad peak and 15.75 V electrical stress separately. Keep every hold in place.
