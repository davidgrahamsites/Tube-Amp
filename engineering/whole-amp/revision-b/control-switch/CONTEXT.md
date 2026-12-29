# T05 control discharge switch

This module owns an independent electrical study of sudden local supply loss at the T05 controls. The carrier owner retains all sealed board files and release decisions. Keep fabrication, purchase, connection and power on hold.

## Inputs

Read the [T05-C intent](../../return-carrier/revision-c/evidence/intent.json), [earlier limits](../control-bounds/index.html) and [clamp trial](../control-recovery/index.html). Keep the TI input limits, voltage, temperature, current direction, contacts, command capacitance and service tolerance explicit. Use only China suppliers.

## Process

Evaluate the current through every control path during a 50 µs local drop without warning. Keep command polarity, startup, FAULTZ operation and dissipation separate. Compare maker guarantees with the trial assumptions. Use short offline calculations only.

## Outputs

Read the [decision and limits](index.html) and the [receipt](results.json). Keep the unprotected shunt trial out of T05-C. The calculator [paths.py](paths.py) owns the simple feed and discharge paths. [design.py](design.py) owns the priority circuit and source demand. [pulse.py](pulse.py) checks order and peak voltage. [mainland.py](mainland.py) reads [six new catalog samples](parts.json). [verify.py](verify.py) verifies the sealed inputs and records derived results. [test_switch.py](test_switch.py) checks the calculations and expected failures.

Run offline from this directory.

```sh
P=/Users/appleadmin/Library/Caches/RenegadeEngineering/current/thermal313/bin/python3
nice -n 18 "$P" -B mainland.py
nice -n 18 "$P" -B verify.py
nice -n 18 "$P" -B test_switch.py
```

Use `mainland.py --refresh` only for a new public catalog sample. Use `verify.py --save` only to replace this local result after a reviewed change. Preserve the earlier evidence. No hardware, native file or catalog changes.

## Human check

Trace each fast current path at U2. Confirm the 100 kΩ series condition for fast edges. Look for reverse power, excess idle current, a lost wire and any uncontrolled turn-on. Keep unsupported pin behavior open.
