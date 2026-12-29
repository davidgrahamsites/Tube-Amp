# Verify independent preamp shutdown in the model

The T06 supply reviewer owns this FB-487 trial. Keep the existing circuit files and measured records untouched. The [engineering report](index.html) records the design choice and remaining holds.

## Inputs

Use the [electric build](../../../../../../BUILD_VARIANT.md), [CB-338 and CB-340 designs](../../../../simulation/main-supply-review.html#cb338), [prior gate trial](../index.html#backup), [numerical corrections](../recovery/index.html) and the existing private US1M cache. Follow the [China sourcing rule](../../../../../../brain/records/DEC-023-china-sourcing.md) before physical selection. The trial assigns no new part or seller.

## Process

This is a circuit simulation study. Use the existing KiCad ngspice runtime, NumPy and Python with assertions. Use at most two low-priority workers. Keep only compact measurements. No hardware control or orders are part of the work.

- [guard_trial.py](guard_trial.py) owns the detector, permit and receiver models. [sense_meter.py](sense_meter.py) reads the electrical and timing results.
- [cases_guard.py](cases_guard.py) and [edge_cases.py](edge_cases.py) retain baseline and fault cases. [passive_choice.py](passive_choice.py), [watch_cases.py](watch_cases.py) and [last_phase.py](last_phase.py) compare the returns, heartbeat detection and the slowest sampled phase.
- [port_meter.py](port_meter.py) reads current contributions separately. [cold_start.py](cold_start.py) reuses the prior 132 V cold startup with a continuous bias approximation.
- [allowance.py](allowance.py) calculates the budgets. [check.py](check.py) rebuilds circuits and checks the archived outcomes, including negative controls.

Run the saved checks in this folder. To repeat the transient solves, use the commands in order. Each calculation replaces its own compact outputs. Run the checks again after the solves.

```sh
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
python3 -B check.py
nice -n 14 python3 -B cases_guard.py 0
nice -n 14 python3 -B cases_guard.py 1
nice -n 14 python3 -B edge_cases.py
nice -n 14 python3 -B passive_choice.py
nice -n 14 python3 -B watch_cases.py 0
nice -n 14 python3 -B watch_cases.py 1
nice -n 14 python3 -B last_phase.py
nice -n 14 python3 -B port_meter.py
nice -n 14 python3 -B cold_start.py
python3 -B check.py
```

## Outputs

Read the [evidence map](evidence/CONTEXT.md) and the [summary](evidence/summary.json). All records are calculations or model results. Reaching the end of a run gives no hardware approval.

## Human check

Trace the linear model from a 285.424 V reservoir to both actual detector thresholds. Check the channel opening against total port current. Open each independent link in the fault records. Confirm that a stuck transmitter still defeats cutoff. Keep the floating supply and isolation paths unqualified.
