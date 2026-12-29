# T05-B local supply sensitivity

The rail reviewer owns this isolated 15.75 V electrical load comparison. The T05-B owner retains geometry, heat solvers, seals and all authorization decisions. Keep fabrication, order, connection and power on hold.

## Inputs

Use the [original T05-B loads](../../return-carrier/revision-b/analysis/evidence/board-loads.json), [contact model](../../return-carrier/revision-b/analysis/closed_b.py), [fitted commands](../evidence/fitted-switching.json), [idle current](../../simulation/return-mode-current.json) and [support assumptions](../../return-carrier/heat-inputs/conditions.json). Use the checked LoopViz source and current model cache.

## Process

[rail_drive.py](rail_drive.py) exposes the load reader. [ledger.py](ledger.py) reconciles each component and copper loss. [reference.py](reference.py) checks the original 15 V cases. [pulse_case.py](pulse_case.py), [switched.py](switched.py) and [integrate.py](integrate.py) derive the separate command and switched current records. Never substitute the proportional model for an absent direct shot.

Run the offline checks in this folder. Keep each process single threaded.

```sh
C=/Users/appleadmin/Library/Caches/RenegadeEngineering/current
P="$C/thermal313/bin/python3"
export PYTHONPATH="$C/loopviz/src" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
nice -n 16 "$P" -B verify_inputs.py "$C/model"
nice -n 16 "$P" -B reference.py "$C/model"
nice -n 16 "$P" -B summary.py "$C/model"
nice -n 16 "$P" -B test_drive.py "$C/model"
```

## Interface

Supply `work` as the existing model cache path. Call `rail_drive.open_reader(work, thin=True)`. Pass that result to `rail_drive.record(work, reader, drive="fixed", endpoint="bound-low", khz=424, feed="C20", controls="equal", contact="ideal")`. Select B or equal. Base uses ideal nominal controls. Stress uses 33 Ω contacts at −1% resistance and 50 µA high pin current. Ideal retains the stress values with zero contact resistance. Set `drive="increased"` for the independent +5% input trial. Keep `drive="scaled"` separate. It is the unchanged-duty assumption. Use `endpoint="idle", drive="idle"` for no input. Keep J2, C20, C21 and C24 separate. Use the same mode for both the load and its tiles.

The direct records use the native Python interpreter and one thread. For an absent command only, run `pulse_case.py "$C/model" bound-low fixed` under the same interpreter and priority above. For an absent 424 kHz pulse only, run `switched.py "$C/model" bound-low fixed 424`. Use the same drive name for both. The scripts retain command samples and final signed moments only. Each refuses to overwrite an existing capture. The offline checks require no new simulation.

## Outputs

Read [the comparison](index.html) and [the calculated receipt](results.json). Use `rail_drive.record` for a single case. Use `rail_drive.scenarios(active_only=True)` to list available direct cases. Each record exposes part heat in `detail["parts_W"]` and copper heat in `tiles(reader)`. [summary.py](summary.py) replaces the compact local receipt only with `--save`. Direct command and pulse records stay separate from source files.

## Human check

Confirm that only the carrier supply changed. Check the input peak, contact state and source kind. Compare R10 and R13 against 49.13102 mW per 5.10 kΩ resistor at ideal closed contacts under stress. Confirm that the calculated idle losses enter once. Keep the board drawing and all hardware holds unchanged.
