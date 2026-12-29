# T05-C loss of the local 15 V supply

This module owns the offline source, stored charge and input-pin checks for the isolated T05-C return carrier. The carrier designer owns native design changes, test decisions and release status.

## Inputs

Read the [sealed C intent](../../return-carrier/revision-c/evidence/intent.json), [existing 15 V records](../../return-carrier/revision-c/analysis/evidence/board-loads.json), [higher rail records](../../return-carrier/high-rail/evidence/matched-c.json), [control limits](../control-margin/index.html), [earlier sudden-loss work](../control-switch/index.html) and [December 23 instrument log](../../../scope-link/evidence/2026-12-23-usb/readings.jsonl). Use the original eight local PWM archives already in the current engineering cache. The [mainland sourcing rule](../../../../brain/records/DEC-023-china-sourcing.md) applies.

## Process

[inputs.py](inputs.py) checks the design, trace sources, commercial identities and historical supply reads. [paths.py](paths.py) reduces the bulk-capacitor and supply loops. [pulses.py](pulses.py) recovers net charge. [cut.py](cut.py) bounds the passive control edge only under the listed shutdown conditions. [analog.py](analog.py) checks the analog midpoint, R17 and the two audio input paths.

Run the following from this directory with the existing local cache. These commands are read-only. No instrument, network connection or simulation is required.

```sh
export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
P="$HOME/Library/Caches/RenegadeEngineering/current/thermal313/bin/python3"
nice -n 18 "$P" -B check.py
nice -n 18 "$P" -B test_rail.py
```

Use `check.py --record` only to rebuild the single result after a reviewed source or model change. Check any change in the inputs and the authored report together. Run the scoped ICM check from the project root. Check offline desktop and phone rendering with the local headless reader.

## Outputs

Read [the report](index.html) and [the saved evidence](evidence.json). [check.py](check.py) reproduces the evidence. [test_rail.py](test_rail.py) uses separate numerical checks and known counterexamples. Keep R17 as a proposal relative to C. Do not alter the native carrier, shared data, controls, equipment or release.

## Human check

Locate J2.1, its actual break point, the positive feed to C21 and C24, and the intact return. Identify every remaining path for stored current. Confirm which side of R17 holds C2. Trace C10 from U1 pins 1 and 2 to U2 pin 10. Compare the worst pin voltage with its own rating. Retain all holds when a path, bias, edge or rating is unknown.
