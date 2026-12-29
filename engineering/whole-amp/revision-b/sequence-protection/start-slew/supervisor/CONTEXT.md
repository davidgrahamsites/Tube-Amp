# T06 supply supervisor

## Owner and interface

Sequence protection owns the calculation from a defined supply fall or open FAST_OK line to the low level at the active-low clear input. The [downstream simulation](../independent/guard_trial.py) owns latch response, the isolation link and sustained switch current. Use a 10 µs trial only under the [reported conditions](index.html#rails). FB-496 keeps the hardware hold.

## Inputs

Use the original [CB-340](../../../../simulation/preamp-run-permit.json), [CB-338](../../../../simulation/preamp-cut-driver.json) and [CB-357](../../../../simulation/preamp-mains-clear.json) records and their project adapters. The [report](index.html) links the TI data sheets and the [sourcing decision](../../../../../../brain/records/DEC-023-china-sourcing.md). No part is selected.

## Process

[envelope.py](envelope.py) calculates thresholds, timing, hold and the 5 V receiver alternatives. [replay.py](replay.py) runs the private ngspice passive tests and original logic adapters. [check.py](check.py) verifies source identities and exact results. Run from this directory with the project Python and the installed KiCad ngspice library.

```sh
/usr/bin/python3 -B check.py --check
```

Run `/usr/bin/python3 -B check.py --save` only when intentionally replacing this study's single receipt after review.

## Outputs

Read the [report](index.html) and [receipt](evidence/supervisor.json). No upstream models, physical files, hardware approvals or operating instructions change.

## Human check

Compare the old highest raw threshold with the guaranteed full-overdrive level. Confirm the 4.2164 µs step stops at latch clear. Check that the open wire and slow sag use different origins. Keep the six missed stuck-high tests and the failed unbuffered 5 V substitution visible.
