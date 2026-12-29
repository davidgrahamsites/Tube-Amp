# Check the two reservoir discharge strings

The fault reviewer owns the two temporary overlays and their calculations. The board owner controls the Power project. Hold fabrication, connection and power.

## Inputs

Read the [two-string requirement](../../revision-b/bleed.html), [separate catch trial](../can-offset/index.html) and [Power inventory](../evidence/power-review.json). Check user locks and source hashes before any staging. The separate catch trial hash starts with `47999137`.

## Process

Run these commands from this folder on the checked KiCad 10.0.6 host. Use one numerical thread. Run one job at a time.

```sh
export TC="$HOME/Library/Caches/RenegadeEngineering/current"
export PYTHONPATH="$TC/loopviz/src"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
export AP="$TC/thermal313/bin/python3"
nice -n 15 "$AP" -B wide_trial.py
nice -n 18 "$AP" -B test_bank.py
```

Use the following entry point for another analysis script. Keep every native read inside the context. Run the solver only after the checked fill.

```python
from bank import stage, PCB, digest, run, read, E
import wide

with stage() as (out, record, external):
    wide.prepare(out)
    report = run(out)
    pcb = out / PCB
    assert digest(pcb) == read(E / 'wide-032.json')['native']
    # Run the external analysis on pcb here.
```

Use `wide.prepare(out)` by itself. It applies the separate catch trial, replaces the common feed, turns D510 and widens the new branch. The chosen route uses a 0.32 mm neck. Pass `wide.prepare(out, 0.40)` to compare the wide route with the 0.40 mm neck. To compare the two longer 0.40 mm routes, use `tilt.prepare(out)` for the turn or `separate.apply(out)` followed by `bank.apply(out)` for the fixed diode. The stage removes the temporary tree on exit. Never write a native proposal in this folder.

To regenerate all receipts after a deliberate design change, use `bank_trial.py`, `assess.py --record`, `tilt_trial.py --record`, `wide_trial.py --record`, `wide_trial.py --neck 0.40 --record`, `compare.py --record`, `drawing.py` and `test_bank.py` in order. Use the interpreter and environment above. The first trial replaces only the fixed placement receipt. The selected trial and control each have a separate receipt. Avoid simultaneous native checks.

## Outputs

Read the [decision and drawing](index.html) and [measurement index](evidence/CONTEXT.md). The `opens.py` model excludes remote hardware. The `ground.py` model credits only locally continuous filled copper. The `branch_rules.py` calculation checks the actual width, wire lengths, fault currents and clearance assumptions. Machine checks never authorize a build.

## Human check

Open the C30 charging route on the drawing. Trace C30.1 to R546.1 and R549.2 to C30.2. Check the corresponding C29 path separately. Inspect each capacitor land, discharge resistor, cable and plated hole. Verify the actual process tolerances before selecting the board.
