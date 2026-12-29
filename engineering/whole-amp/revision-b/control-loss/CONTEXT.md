# T05-A control rail loss

The reviewer owns this offline calculation for the enable and play contacts. The carrier designer owns the schematic, board, contacts, routing and bench program. No hardware change or power test is authorized by this report.

## Inputs
Use [the original carrier controls](../bridge-support/index.html#hold), [the saved paper checks](../bridge-support/screen.json), [the native pin map](../../return-carrier/evidence/pin-map.json), [controller listings](../bridge-support/offers.json), [low-drift listings](../return-duration/resistors.json) and the maker references in [the report](index.html). Preserve the original connectivity as a reduced source record when the carrier changes.

## Process
Run the following checks from this folder. Use the local thermal313 interpreter. Keep each process on one lane. Run `review.py --save` only to replace this folder’s calculated receipt after a reviewed input change.

```sh
PY=/Users/appleadmin/Library/Caches/RenegadeEngineering/current/thermal313/bin/python3
nice -n 18 "$PY" -B review.py
nice -n 18 "$PY" -B test_review.py
```

## Outputs
Use [logic.py](logic.py) for direct current and heat. Use [rail.py](rail.py) for the two capacitor voltages. [review.py](review.py) checks the original [pin map excerpt](original.json) and supplier identities. It compares the calculated [screen](screen.json) with the saved values. [test_review.py](test_review.py) checks those values and integrates the capacitor equations independently. [index.html](index.html) is the authored report. No contact, power or input-current limit has been measured.

## Human check
Trace both independent contacts. Locate the 100 kΩ pin feeds and all shunts. Check MUTE, SDZ and MODSEL against the falling rail. Treat the unknown input currents and wiring capacitance as open until resolved.
