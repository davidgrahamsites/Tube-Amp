# Vent paths above C29 and C30

Owner: mechanical integration. One job: check the fixed B1 tray and the projected Main board above two proposed Rubycon cans. Work estimate: one local geometry pass and a cold fit check. Keep B1 and the separate Power trial read-only.

## Inputs

Read [the tray offsets](../trial.json), [tray result](../../evidence/fit.json), [can dimensions](../../can-parts/sources.json), [Power clearance trial](../../clearance/evidence/power-geometry.json), [Main](../../cad/main/Main_B.kicad_pcb), [plug sweep](../../mating/evidence/sweep.json) and [cabinet measurements](../../../mechanical/fit-register.json). The board faces and top view follow [the tray method](../tray.py). The can owner checks terminal and adjacent component fit.

## Process

Run from this folder. Use the project's pinned LoopViz reader and one low-priority process. [main_paths.py](main_paths.py) checks the saved Main copper and footprint boxes. [check.py](check.py) checks the tray, wire, speaker, fastener and cover limits. [projection.py](projection.py) draws the two axes over the saved Main outlines. Use the commands below to compare the stored results. Add `--write` only after reviewing a changed input. Do not drill or modify a board here.

```sh
export CURRENT="$HOME/Library/Caches/RenegadeEngineering/current"
export PYTHONPATH="$CURRENT/loopviz/src" PYTHONDONTWRITEBYTECODE=1
export VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
nice -n 18 "$CURRENT/thermal313/bin/python3" -B check.py
python3 -B projection.py
```

## Outputs

Read [the fit review](index.html) with [the calculation record](evidence/checks.json) and [the projected axes](evidence/axes.svg). Treat hole sizes and radial error budgets as trials. Any revised layout has its own drawing and checks. The component drawing does not give the vent opening dimensions.

## Human check

Compare the actual vent location, can height, solder tails, closed tray and wiring with the cold mock-up. Check the overhead board and the discharge path with the capacitor maker. Check the speaker frame and mounting hardware before placing the tray. Stop if any cable or support crosses a vent. No hardware, sourcing or fabrication approval here.

## Centered Main trial

Keep [B1](index.html) separate from the [centered trial](centered.html). Use the same environment as above. Supply the cached Main film and vent boards with their matching JSON receipts in one folder. [centered.py](centered.py) reads both boards with LoopViz. It checks the KiCad 10.0.6 process exit and the native boxes from [face_read.py](face_read.py). The [view builder](center_view.py) draws only the reviewed shapes. Compare the two views with the native board and check the C14 marking against a fitted part.

```sh
nice -n 18 "$CURRENT/thermal313/bin/python3" -B centered.py --source "$CURRENT/model/board"
python3 -B center_view.py
```

Read [the centered measurements](evidence/centered.json) and [two local views](evidence/centered.svg). The 0.25 and 0.50 mm allowances test sensitivity. Verify production tolerances and the vent path independently.

## Translation sensitivity

Run `nice -n 18 "$CURRENT/thermal313/bin/python3" -B sensitivity.py` in the same environment. Compare [these four cases](evidence/sensitivity.json) with the [staggered offsets](centered.html#shift). The input remains the first centered Main. Check the pad pair R23.1 and C14.2 first. Check DR_BASS_BOTTOM and COIL_CH against the changed locations before relying on any new route.

## Rerouted Main check

Read [the routed result](centered.html#wide) and [the separate receipt](evidence/wide.json). Run [wide.py](wide.py) and [wide_view.py](wide_view.py) with the same interpreter and environment as centered.py. Both use the existing centered board and the routed board under the wider subfolder. Compare the front traces next to J1016 and C16 with [the ground projection](evidence/paths.svg). Inspect the printed C14 reference on an actual populated board. Do not treat this projection as a measurement of return current.
