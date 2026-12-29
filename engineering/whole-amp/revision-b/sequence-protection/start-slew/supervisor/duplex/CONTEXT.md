# Independent slow-loss pickups

## Owner and interface

T06 sequence protection owns the FB-501 pickup and command tests. They stop at two separate receiver permission levels. Keep the 4.75 V requirement. The 4.90 V estimate is conditional.

## Inputs

Use the [original supervisor receipt](../evidence/supervisor.json), the [receiver boundary](../../independent/expiry/index.html) and the part data linked in the [report](index.html).

## Process

[limits.py](limits.py) checks extreme values and ramps. [dual.py](dual.py) checks two reset-priority paths. [check.py](check.py) validates and compares the local receipt. Run in this folder.

```sh
/usr/bin/python3 -B check.py --check
```

Use `--save` only to replace this receipt intentionally.

## Outputs

Read the [report](index.html) and [receipt](evidence/duplex.json). These calculations authorize no physical changes.

## Human check

Compare the 4.75 V limit with both the G50 release and the amplified channel. Confirm that paired faults can defeat both commands and that no switch-current result is inferred.

## Separate 4.75 V study

[window.py](window.py) checks the installed ranges against [CB-503](../../../../../control-switching/results/u3-reset-window.json). [rearm.py](rearm.py) runs the read-only TI model through the existing ngspice adapter. [reset_check.py](reset_check.py) verifies both controls and repeats the 10 transient cases. The first checker preserves the failed G50 comparison. Run this second command as well.

    /usr/bin/python3 -B reset_check.py --check

Compare the two abrupt failures and the 1.751 mV margin in the [updated trial](index.html#replacement). The second checker owns only [reset.json](evidence/reset.json). Use its --save option only for an intentional recalculation.
