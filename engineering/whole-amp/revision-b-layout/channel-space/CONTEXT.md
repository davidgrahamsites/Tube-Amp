# Power board passage and support check

## Owner

Measure the final Power and Control review drawing. Preserve the earlier trials. The integration owner retains all native jobs, wiring decisions, installation and release. Nothing here writes to a board or authorizes operation.

## Inputs

Use the [installed Power board](../boards-review/power/PowerControl_B.kicad_pcb), [Main mounting holes](../boards-review/main/Main_B.kicad_pcb), [identity](../board-set/evidence/identity.json) and [earlier Disk trial](../slot-budget/index.html). Read the [tray placement](../fit/trial.json), [film height](../../mechanical/fit-register.json) and [frame wall](../../three-board-layout/chassis.json). Use the current Power board placement from the tray trial. The old chassis card supplies only the floor thickness.

## Process

`reader.py` checks the source and staged geometry. It reuses the existing [slot calculations](../slot-budget/reserve.py), [fill reader](../slot-budget/readback.py) and [visible projection check](../early-space/overlap.py). `dimensions.py` calculates the tray position and error cases. `final.py` owns the small evidence records. `test_seat.py` verifies the equations and all 218 rows.

Follow the direct and exposed surface limits in the [spacing table](../../revision-b/rules/spacing.py). Count fixed pairs within 12 mm of a conductor on B_PRE, B_EARLY, EARLY_A, EARLY_B or HREF intersecting X = 0–85 and Y = 0–82 mm. Count one physical pair once across shared layers. Compare plane fills separately. Identify repeated pad numbers by their physical centers. Charge each pair one combined adverse edge movement. Shorten the guaranteed through cut at both ends independently. Check width contraction separately.

## Outputs and replay

Read the [review](index.html), [final measurements](seat.json) and [pair list](pairs.csv). `bend.json` preserves the first HREF failure. `center.json` preserves the corrected electrical route before the H4 movement. A control can be replayed from the exact temporary board while retained. No extra native copy is needed.

Run the checks from this folder. They compare results without changing the evidence.

```sh
C="$HOME/Library/Caches/RenegadeEngineering/current"
P="$C/thermal313/bin/python3"
export PYTHONPATH="$C/loopviz/src" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
nice -n 18 "$P" -B final.py
nice -n 18 "$P" -B test_seat.py
```

The optional commands `reader.py Bend` and `reader.py Center` require the original staged files and clean native reports. The `--write` flag is reserved for intentional replacement of local numerical receipts.

## Human check

Confirm the two C12.2 pad centers. Trace both ends of the 0.40 mm In3 section. Check the nearest HREF diagonals and H4 against the saved ground fills. Verify the support at tray coordinates (34.20, 75.45) mm. Confirm the finished groove, registration, insulation, forming and heat separately. Retain all hardware holds.
