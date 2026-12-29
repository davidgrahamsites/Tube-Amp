# T05 return during a held tone

The duration reviewer owns this comparison. Read [the report](index.html). The carrier designer owns the board, pulse generator, trace cache and routing. Preserve the original amplifier, U6 settings, owner tests and hardware holds.

## Inputs
Use [the 54 matched cases](../evidence/choke-fitted.json) and the [long-tone meter](../return-match/tone_hold.py). Use the 600-step and 1,200-step records linked in the report. Use the six aligned pulse traces from the read-only local model cache. Use [the three foil estimates](../../return-carrier/evidence/junctions.json) from the 0.035 mm calculation. Distinguish each route to the shunt from the total resistance after both shunts.

## Process
Run these commands from this folder. Use one CPU lane. Keep the browser headless. Leave other jobs and hardware alone.

```sh
CACHE=/Users/appleadmin/Library/Caches/RenegadeEngineering/current
PY="$CACHE/thermal313/bin/python3"
MODEL="$CACHE/model"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1
nice -n 18 "$PY" -B pulse_reference.py "$MODEL"
nice -n 18 "$PY" -B estimate.py
nice -n 18 "$PY" -B grades.py
nice -n 18 "$PY" -B foil.py
nice -n 18 "$PY" -B bracket.py
nice -n 18 "$PY" -B compare.py
nice -n 18 "$PY" -B sheets.py
nice -n 18 "$PY" -B test_duration.py
```

These commands check the retained products. No circuit replay or web request is needed. To rebuild a derived JSON, add --save to its calculator. Keep the original records immutable. The separate public readers resistors.py, timing.py and sheets.py require --refresh to replace their dated snapshots. A new snapshot changes source identities. Do not use refresh as an offline check.

The following independent replays are costly. Use them only for a new calculation. Each process writes one JSON in this folder. The request keeps the original 2,400-step input identity. The outer steps field records the actual integration ceiling. Each process checks peak resident memory against 350 MB. Run serially.

```sh
nice -n 18 "$PY" -B solve.py "$MODEL" low-fine 1 2400 18 784 .0006 .006
nice -n 18 "$PY" -B solve.py "$MODEL" high-held 2 600 720 784 .0006 .006
nice -n 18 "$PY" -B wire.py "$MODEL" heavy-low 1 1200 18 three 783.75 4.1 5 1.25
nice -n 18 "$PY" -B wire.py "$MODEL" heavy-high 2 1200 18 three 783.75 4.1 5 .75
nice -n 18 "$PY" -B bound.py "$MODEL" 1
nice -n 18 "$PY" -B bound.py "$MODEL" 2
```

## Outputs
The stable domain calculations are estimate.py, grades.py, foil.py and bracket.py. Settings and endpoint construction stay in settings.py and rescale.py. The simulation entry points are solve.py, wire.py and bound.py. `pulse_reference.py` reads the owner's waveforms. `compare.py` checks current, voltage, heat and transfer assumptions. The public source readers produce separate JSON. The report is authored HTML. The direct observations and reduced comparisons are separate JSON products.

## Human check
Check the lower endpoint at maximum copper. Check the upper endpoint at zero copper. Require the same nominal capacitor totals and gain components. Confirm the retained gain for each cold specimen. Compare the six switched traces with their original averaged references. Do not credit the 720-cycle run to the final graded circuit. Do not add carrier loss twice. Check the open tolerances and supply limits before any board decision.
