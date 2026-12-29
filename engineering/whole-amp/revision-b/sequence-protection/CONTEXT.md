# Check the 220 V winding under repeated drive requests

The winding reviewer owns this model comparison. Keep the original opening inhibit, independent current limits, restart latch and equipment holds in force. This module has no hardware output.

## Inputs

Use the existing [warm circuit](../power/winding_capture.py), [repeat limits](../repeat-limit.html), [gain and timing checks](../winding-heat.html), [rating test](../power/rating.py) and [saved-file inhibit](../commission/inhibit.py). Use the existing private warm model cache. The cache needs the seven traces named in the opening-train records, the corresponding warm decks and their dependencies. The separate [regulator trial](program/CONTEXT.md) and [gate feeds](feed/CONTEXT.md) change only numerical resistance values. No hardware or part change enters the original comparison.

## Process

[Read the full comparison](index.html). Keep the original comparisons separate from the shorter-command test.

- [floor.py](floor.py) replays only the original nominal-drive samples. It checks each input hash against its opening-train record.
- [warm.py](warm.py) runs the original 220 V command three times in one circuit. [reduced_drive.py](reduced_drive.py) runs the two limited commands and records the three high-voltage winding currents.
- [observe.py](observe.py) carries each detector state. [account.py](account.py) verifies the source, reduces the trace and removes that temporary acquisition only after reading back its receipt. [edge_timing.py](edge_timing.py) checks the two timing definitions without changing the transient.
- [width.py](width.py) moves each return 1 ms earlier at 220 V. [train_math.py](train_math.py) checks both markers, the same 2.700 s end and the source with an additional 1 ms of reference.
- [marker_audit.py](marker_audit.py) uses only synthetic signals to check the original latch and additional saved-file review. It preserves their different width rules and every prior hold.
- [synchronous.py](synchronous.py) compares a 99.960 ms fall start at 220 V with both earlier results. [command_edges.py](command_edges.py) separates the source command from the first sample above baseline.
- [gain_room.py](gain_room.py) recovers opening equalities from the four recorded gains. Hold the sample assignments and starting errors fixed. Check each fitted response against the unused gain.

Run these short checks in this folder. Keep Python assertions enabled.

```sh
set -e
base="$HOME/Library/Caches/RenegadeEngineering/current"
py="$base/thermal313/bin/python3"
model="$base/model"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
nice -n 18 "$py" -B floor.py "$model" --check
nice -n 18 "$py" -B edge_timing.py "$model" --check
nice -n 18 "$py" -B unit_checks.py "$model" --check
nice -n 18 "$py" -B account.py "$model" control limited reduced --check
nice -n 18 "$py" -B performance.py "$model" --check
nice -n 18 "$py" -B width.py "$model" --check
nice -n 18 "$py" -B marker_audit.py --check
nice -n 18 "$py" -B synchronous.py "$model" --preview
nice -n 18 "$py" -B gain_room.py --preview
```

Use this longer sequence to solve the circuits again. Run one process at a time. It needs the original local ngspice library. Check each result before starting the next. A mismatch leaves the earlier receipt in place.

```sh
nice -n 18 "$py" -B warm.py "$model" 220:800:256:200:100
nice -n 18 "$py" -B account.py "$model" control
nice -n 18 "$py" -B reduced_drive.py "$model" reduced
nice -n 18 "$py" -B account.py "$model" reduced
nice -n 18 "$py" -B reduced_drive.py "$model" limited
nice -n 18 "$py" -B account.py "$model" limited
nice -n 18 "$py" -B performance.py "$model"
nice -n 18 "$py" -B width.py "$model"
nice -n 18 "$py" -B synchronous.py "$model"
```

## Outputs

Keep [numerical receipts](evidence/CONTEXT.md) separate from these calculation sources. The [reader](index.html) is the decision record. The current circuit and calibration files remain unchanged.

## Human check

Compare the actual third opening with the earlier copied opening at 220 V. Check the 132 V reading before the first request. Read the fundamental power during each command and recovery. Account for the complete return edge before interpreting a marker. An earlier stop stays latched.
