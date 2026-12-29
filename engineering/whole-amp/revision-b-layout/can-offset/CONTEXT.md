# Check clearance at C29 and C30

The fit reviewer owns the comparison and temporary overlay. The board owner controls native projects. Keep fabrication, connection and power on hold.

## Inputs

Use the exact [Power review](../power-review/CONTEXT.md) and [inventory](../evidence/power-review.json). Read the [mechanical reserve](../can-room/index.html), [manufacturer data](../can-parts/sources.json), [clearance methods](../clearance/index.html) and [charge and fault cases](../../revision-b/charge.html).

## Process

Run these commands from this folder. Use the checked KiCad 10.0.6 installation. Use the project's cached LoopViz and the single-thread Python environment.

```sh
export TC="$HOME/Library/Caches/RenegadeEngineering/current"
export PYTHONPATH="$TC/loopviz/src"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
export AP="$TC/thermal313/bin/python3"
nice -n 18 "$AP" -B trial.py
nice -n 18 "$AP" -B test_trial.py
```

Use `trial.py --record` only to replace the numerical record. Then run `draw.py` and `test_trial.py` with the same interpreter. Retain one set of results. Keep all native files in the temporary directory. The stage checks user locks and source hashes before copying and after use.

Use this interface inside a separate analysis script. Keep the same environment. Do all board reads inside the context.

```python
from staging import stage, run_drc, PCB
import separate

with stage() as (out, record, external):
    separate.apply(out)
    status, report = run_drc(out)
    if status:
        raise SystemExit(status)
    checked_board = out / PCB
    # Run the analysis on checked_board here.
```

Load `separate.py` for the selected trial. It uses the edits in `overlay.py` and replaces the common branches. Calling `overlay.apply(out)` alone produces the rejected common branch. Use `audit.measure(out, separate.GROUPS)` to compare the selected foil and contacts. The `fit.py` module measures bodies. The `fault.py` module removes one connection at a time. No operation in this module creates a native project here.

## Outputs

Read the [engineering report](index.html) and [checks](evidence/CONTEXT.md). Use the board hash and the per-net fingerprints to match any external thermal or current calculation.

## Human check

Inspect the anode paths from J1106.5 and both cathode joins at C29.1. Identify the shared discharge feed into R501.1. Compare the inductor return and the J1111 ground neck. Confirm polarity, lead bends, actual body offsets, cable support, plug access and top clearance on the unpowered layout. The board owner must review the open conditions before any change to the checked project.
