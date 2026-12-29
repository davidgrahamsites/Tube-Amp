# T05 control device limits

This module owns one independent check of U2 control-pin limits and a lower-impedance option. The carrier owner retains all sealed board files, the heat calculations and release decisions. Keep purchases, fabrication, connection and power on hold.

## Inputs

Read the [C board intent](../../return-carrier/revision-c/evidence/intent.json), the [recovery study](../control-recovery/index.html) and the original maker sources in the report. Keep the ±50 µA sensitivity separate from measured behavior. Use only China listings for additional parts.

## Process

Compare each published value to its stated pin, voltage, temperature and test condition. Keep the 100 kΩ fast-edge requirement and both absolute input limits. Check the proposed path at the original rail slew and command-loss conditions. Include independent failure cases. Use only local offline calculations and read-only manufacturer and mainland seller evidence.

## Outputs

Read [the report](index.html) and [the checked receipt](results.json). [limits.py](limits.py) owns the current and slew equations. [stage.py](stage.py) defines a separate conditional supply interface. [steps.py](steps.py) checks time histories. [receipt.py](receipt.py) verifies the C seal and records derived numbers. [mainland.py](mainland.py) reads supplier fields. [test_limits.py](test_limits.py) verifies identities, independent calculations and retained failures.

Run the offline checks here.

```sh
P=/Users/appleadmin/Library/Caches/RenegadeEngineering/current/thermal313/bin/python3
nice -n 18 "$P" -B mainland.py
nice -n 18 "$P" -B receipt.py
nice -n 18 "$P" -B test_limits.py
```

Use `mainland.py --refresh` only for a new public snapshot. Use `receipt.py --save` only to replace the local derived results after reviewed input changes. Preserve existing holds. The interlock and separate supply are unimplemented.

## Human check

Match U2 to the exact ordering code. Check the current direction at a low pin, a high pin and a pin on a falling supply. Inspect the startup and command-loss behavior and verify that no assumption becomes a maker guarantee.
