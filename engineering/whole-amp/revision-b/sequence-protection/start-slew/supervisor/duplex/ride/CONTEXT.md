# T06 rapid 5 V loss

## Owner and inputs

The supervisor reviewer owns FB-509 from the incoming 5 V edge to each clear pin. Use the [two failed runs](../evidence/reset.json), [TI adapter](../rearm.py) and [earlier feed](../../../breaker/leakage/CONTEXT.md). Preserve these earlier files.

## Process

[edge.py](edge.py) calculates voltage and timing limits. [transient.py](transient.py) runs the local edge and replays it with the original model. [reserve5.py](reserve5.py) checks isolated charge budgets and startup. [port.py](port.py) runs the existing complete feed in a separate interpreter. Use the installed KiCad ngspice library, the project Python with NumPy and the original private diode cache.

    /usr/bin/python3 -B check.py --check

Use --save only to intentionally replace this study’s one receipt.

## Outputs

Read the [report](index.html) and [results](evidence/ride.json). Nothing in this module approves hardware.

## Human check

Compare the unheld 4.50 V crossing with both pin times. Keep the missing-supply controls, separate logic power and 100 µA feed test distinct.

## FB-511 power check

Read the [24 V budget](power.html). [power.py](power.py) uses the existing input allowance, the two monitor limits, the revised guard, the fast reset taps and the separate receiver and backup allowances. Compare both supplies with the same reserve. Check regulator heat and charge before crediting hold time.

    /usr/bin/python3 -B power.py --check

Use --save to replace only [power.json](evidence/power.json). Check that the incoming 5 V load stays separate and that a wider guard resistor tolerance fails.
