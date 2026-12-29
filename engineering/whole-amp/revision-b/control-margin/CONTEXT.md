# T05 control margin

This module owns the offline comparison of changes to three resistor values. The T05-A and T05-B owners retain the sealed boards, records and authorization decisions. No layout, device connection, operating sequence or purchase belongs here.

## Inputs

Use the [T05-A evidence](../../return-carrier/evidence/pin-map.json), [T05-B intent](../../return-carrier/revision-b/evidence/intent.json), [original control study](../control-loss/index.html), [source listings](../return-duration/resistors.json), [other listings](../bridge-support/offers.json) and the maker references in the report.

## Process

Run these commands in this folder. Run `record.py --save` only after a reviewed input change to replace the local receipt.

```sh
P=/Users/appleadmin/Library/Caches/RenegadeEngineering/current/thermal313/bin/python3
nice -n 18 "$P" -B record.py
nice -n 18 "$P" -B test_margin.py
```

## Outputs

Read [the report](index.html) and [the calculated receipt](results.json). [bias.py](bias.py) checks static pin currents and heat. [dynamic.py](dynamic.py) compares ramp examples and calculates a bound for arbitrary contact schedules. [record.py](record.py) checks source identity. [test_margin.py](test_margin.py) integrates example histories independently.

## Human check

Check that R10 returns SD_CMD to ground. Confirm that R13 feeds MUTE_CMD from the same local supply. Confirm that R15 shunts pin 12 after R14. Inspect both voltage limits, pin current direction, lead capacitance and the two local heat sources. Keep both boards on hold.
