# T06 expiry after the pulse source • FB-496

The T06 switching reviewer owns the model and results under this folder. Do not edit the previous shunt, sensor or supervisor evidence here.

## Inputs

Use the existing paired sensors, six-resistor twin trial and parent ngspice runtime. The separate supervisor study defines when a 10 µs qualifier applies. The 90 µs stress value is an input. Neither timing is an inferred hardware measurement.

## Process

- trial.py owns the split gate receiver and exposes `build(chosen(**options))`. The default is a 90 µs loss, 5 µs independent inhibits, a forced clock and one failed clamp. Branch A opens. Branch B loses one bleed. Use `event='rise', initial=285.424, ms=4` for a rising-voltage case.
- meter.py collects detector, gate, power and port readings. The two feeds use separate switches. The ideal local voltages refer to the same floating return.
- pilot.py checks inhibit delay. expiry_lanes.py runs the primary matrix. challenge.py adds alternate drive, load and timing conditions. markers.py resolves the voltage crossings.
- initial.py rechecks the first time sample of each original circuit. It uses the same saved vectors, step and end time. The ngspice command `stop after 1` ends the replay early. The regular meter also rejects a starting error of 1 mV or more.
- check_expiry.py rebuilds the circuits and classifies the records. Run the checker first. Run each simulation command only to replace that module’s evidence. Use at most two low-priority lanes.

```sh
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
python3 -B check_expiry.py
nice -n 14 python3 -B pilot.py
nice -n 14 python3 -B expiry_lanes.py 0
nice -n 14 python3 -B expiry_lanes.py 1
nice -n 14 python3 -B challenge.py 0
nice -n 14 python3 -B challenge.py 1
nice -n 14 python3 -B markers.py
nice -n 14 python3 -B initial.py
python3 -B check_expiry.py
```

Review changed evidence before refreshing a receipt with `python3 -B check_expiry.py --record`. Hash paths start at start-slew/.

## Outputs

Read [the decision](index.html) and [the evidence map](evidence/CONTEXT.md). The module creates scalar records only. Hardware, PCB and common series interruption are outside this model.

## Human check

Compare primary rows 8 and 55. Recalculate the open time of marker 0 relative to 297.4 V. Verify that forced refresh fails with both inhibits stuck. Compare the restart against the pre-arm control and confirm no release without a fresh command.
