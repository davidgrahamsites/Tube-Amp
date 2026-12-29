# T05 control recovery

The control reviewer owns this independent electrical comparison and the diode shortlist. The carrier owner retains both sealed boards, their bills of materials, heat models and all authorization decisions. Keep purchase, fabrication, connection and power on hold.

## Inputs

Read the [sealed T05-B intent](../../return-carrier/revision-b/evidence/intent.json), [earlier control results](../control-margin/results.json), [passive ramp equations](../control-loss/rail.py), [control ratings](../control-ratings/index.html), [resistor listings](../return-duration/resistors.json), [bridge listings](../bridge-support/offers.json) and [new listings](parts.json). Follow the TI and maker links in the report. Use only the mainland China channel.

## Process

Run from this folder. Normal checks are offline and single-threaded. The receipt factory checks the sealed board identities and both earlier heat allocations. It has no heat solver or hardware interface.

```sh
P=/Users/appleadmin/Library/Caches/RenegadeEngineering/current/thermal313/bin/python3
nice -n 18 "$P" -B parts.py
nice -n 18 "$P" -B record.py
nice -n 18 "$P" -B test_recovery.py
```

Use `parts.py --refresh` only for a new public mainland price snapshot. Use `record.py --save` only after reviewing changed inputs. Each command replaces only its own local JSON file. Review the authored report against the new results.

## Outputs

Read [the engineering report](index.html) and [source-bound evidence](results.json). [electrical.py](electrical.py) checks logic, contact loss, current, heat and analytic limits. [transient.py](transient.py) solves short illustrative diode waveforms. [record.py](record.py) owns calculation storage. [parts.py](parts.py) reads mainland public pages. [test_recovery.py](test_recovery.py) checks independent node solutions, prior failures and numeric limits.

## Human check

Trace each diode from local ground through its own U2 pin to local PVCC. Confirm that J4 enables high and J5 pulls MUTE low. Check the 102 kΩ feeds with the 34.8 kΩ shunts. Compare the hot reverse budget, the cold forward limit, the forced low failure and the two release examples. Preserve the hardware holds. No board temperature or part fit follows from this check.
