# Recover six stopped preamp switching cases

The T06 supply reviewer owns this numerical correction. Keep the [previous study](../index.html) and every previous receipt unchanged.

## Inputs

Read [the original model](../deck.py), [case list](../isolated.py), [legacy solver](../solve.py), [archived results](../evidence/summary.json) and [device limits](../../../preamp.html). Use the project KiCad ngspice runtime and NumPy. No supplier selection or hardware change enters this check.

## Process

- [adapter.py](adapter.py) combines the two series resistances in one branch. It can also copy the switch sense voltage without drawing current.
- [pilot.py](pilot.py) records two alternative numerical representations. Keep these comparisons separate from coverage.
- [replay.py](replay.py) maps each previous stop back to its original row. It repeats the original tolerances and adds control comparisons. [precision.py](precision.py) checks tighter absolute tolerances. [strict.py](strict.py), [absolute.py](absolute.py) and [refine.py](refine.py) isolate solver sensitivities. [roots.py](roots.py) independently checks the behavioral switch equation and the refined tolerance.
- [check.py](check.py) verifies the historical mapping, source identities, transient checks and control comparisons.

Use Python with assertions from this folder. Run the saved checks first. To repeat the solves, use the listed commands in order. Each command replaces its own compact result.

```sh
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
python3 -B check.py
nice -n 15 python3 -B pilot.py cccs helper
nice -n 15 python3 -B replay.py 0
nice -n 15 python3 -B replay.py 1
nice -n 15 python3 -B precision.py 0
nice -n 15 python3 -B precision.py 1
nice -n 15 python3 -B refine.py 0
nice -n 15 python3 -B refine.py 1
nice -n 15 python3 -B strict.py 0
nice -n 15 python3 -B strict.py 1
nice -n 15 python3 -B absolute.py 0
nice -n 15 python3 -B absolute.py 1
nice -n 15 python3 -B roots.py 0
nice -n 15 python3 -B roots.py 1
python3 -B check.py
```

## Outputs

Read the [decision](index.html) and [evidence list](evidence/CONTEXT.md). This study does not close a hardware or safety decision.

## Human check

Trace case 22 through the two resistor values. Confirm that its diode remains unchanged. Trace case 60 through the unity voltage copy. Check the original voltage difference in the switch-current equation. Compare both resolutions and the completed controls. Check each new result against the original stop ID.
