# Limit preamp cutoff inrush

**FB-496.** Follow the [fast supervisor](supervisor/CONTEXT.md), [split receiver](independent/expiry/CONTEXT.md) and [backup cutoff](breaker/CONTEXT.md) for the latest T06 timing study. Retain earlier experiments as controls.

**FB-470.** Read the [six-case recovery](recovery/CONTEXT.md) after the original replay. Keep the original 91 completions and 42 interruptions intact.

The T06 supply reviewer owns this model trial. Keep it outside the sealed board and the B1 supply regression. No board, order or operating change follows.

## Inputs

Use the [existing preamp limits](../../preamp.html), [programmed cold-start record](../program/evidence/start-abrupt.json), [rating-divider comparison](../program/index.html#start) and [trip allocation](../../../tools/check_preamp_local_cut.py). The [report](index.html) links the device limits and assumptions. Check the [China sourcing rule](../../../../../brain/records/DEC-023-china-sourcing.md) before selecting any physical part. This trial selects none.

## Process

- [deck.py](deck.py) builds private trial circuits from the original T06 adapter. [solve.py](solve.py) reads currents, voltages and charge balance.
- [isolated.py](isolated.py) defines the 550 V cases. [retry.py](retry.py) keeps unsuccessful retries. [first_order.py](first_order.py) tests numerical damping separately. [wire.py](wire.py) removes a shorted diode.
- [coupled.py](coupled.py) rebuilds the previous 132 V deck before changing the gate network. [trip.py](trip.py) checks opening into a fixed threshold with the downstream path shorted. [backup.py](backup.py) checks the independent shutdown option against the three failed trip models.
- [check.py](check.py) checks the saved results, source identities, algebra and circuit hashes. Run it in this folder with the project's private US1M model in the current engineering cache and Python with NumPy and ngspice.

```sh
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
python3 -B check.py
```

To repeat the solves, run the following commands individually. Each command replaces its own compact outputs. Use the same interpreter and cache. The last command checks the new results against the existing record.

```sh
nice -n 14 python3 -B isolated.py
nice -n 14 python3 -B retry.py
nice -n 14 python3 -B first_order.py
nice -n 14 python3 -B wire.py
nice -n 14 python3 -B coupled.py
nice -n 14 python3 -B trip.py
nice -n 14 python3 -B backup.py
python3 -B check.py
```

## Outputs

Read the [decision](index.html) and the [record list](evidence/CONTEXT.md). The trial leaves every release and operation hold in place.

## Human check

Compare the archived 1 ms delay case to the new one before comparing full startup. Check that the two return paths share one driver. Keep driver loss separate from a forced low output. Check the thermal cost of the switch and source resistors separately.

FB-487. Follow the [independent receiver](independent/index.html), [dual pickup tests](sense-audit/index.html) and [redundant shunts](independent/twin/index.html). Preserve the failed controls. Keep supply, isolation and timing approval open.
