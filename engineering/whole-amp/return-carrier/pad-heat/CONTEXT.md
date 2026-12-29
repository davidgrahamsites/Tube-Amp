# T05 bridge thermal pad

The pad reviewer owns this comparison. The carrier designer owns the footprint and routing. Budget one short local run. Keep this study separate from the amplifier cooling studies.

## Inputs

Start at the [T05 contract](../CONTEXT.md). Read [the land generator](../design/package.py), the [TI drawing](https://www.ti.com/lit/ds/symlink/tpa3128d2.pdf#page=38), the [China requirement](../../../../brain/records/DEC-023-china-sourcing.md), the [JLC notice](https://www.jlc.com/portal/factoryVisitDetails/65831) and the [assumptions](options.json). The TI drawing hash identifies the reviewed 39-page data sheet. The original 0.55 mm land and selected 0.60 mm land are project dimensions.

## Process

Keep the [outer copper supplement](foil.html) independent of the 90 via comparisons. Use [the foil inputs](foil.json) and the local pad 33 fields of [the native check](../evidence/native.json). The rest of the board can change. `foil_topology.py` checks those fields and models the merged power openings. `foil.py` uses the existing solver for each outer foil thickness. `foil_drawing.py` draws the plane model. Preserve the earlier results digest.

Read the surface-mount footprint string and `thermal_grid()` in memory with `footprint.py`. Check for zero drilled footprint pads. Match all 32 board via centers to the selection in `patterns.py`. Use `network.py` for the quarter-board conduction calculation. Run `calculate.py` for the five variants and 18 cases. Keep `drawing.py` and the HTML reader separate from numerical work.

Use the host engineering interpreter. The calculator sets numerical libraries to one thread and solves one case at a time. Run in this folder.

```sh
python_bin="$HOME/Library/Caches/RenegadeEngineering/current/thermal313/bin/python3"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1
"$python_bin" -B footprint.py
"$python_bin" -B calculate.py
"$python_bin" -B drawing.py
"$python_bin" -B -m unittest -v test_pad
node --single-threaded --v8-pool-size=1 reader.cjs
"$python_bin" -B foil.py
"$python_bin" -B foil_drawing.py
"$python_bin" -B -m unittest -v test_foil
export RENEGADE_READER_DEPS="$HOME/.codex/skills/playwright-skill/package.json"
export RENEGADE_HEADLESS_SHELL="$HOME/Library/Caches/ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-mac-arm64/chrome-headless-shell"
node --single-threaded --v8-pool-size=1 foil_reader.cjs
```

Inspect changed inputs before replacing evidence. For an accepted change, redirect the footprint check to `evidence/source.json`. Run `calculate.py --save`, then `drawing.py --save`. Review both authored tables against the new results. Run the scoped ICM check from the project root. No KiCad, circuit solver or bench connection is needed.

## Outputs

Read the [supplement](foil.html) with the separate [35 µm](evidence/foil-35.json) and [70 µm](evidence/foil-70.json) results. To replace these records alone, run `foil.py --save` and `foil_drawing.py --save`. Use only the isolated Chromium headless shell for the reader check.

Read [the heat-flow report](index.html) and [the calculation evidence](evidence/CONTEXT.md). The selected 32 tented board vias avoid the solder opening. The source check verifies the via list only. Check the actual tenting and ground connections separately. The two 0.55 mm end patterns and both TI treatments remain as controls. The model compares a thermal path to ground sheet edges only. It grants no procurement, assembly or power release.

## Human check

Check both 1.600 mm layer sums. Confirm that the two refined power outlines bracket the native overlap. Compare the local resistances at the same 1 W input.

Check the 0.370 mm hole gap and the 0.170 mm land gap from the nearest end row. Match both ground sheet exit powers to 1 W. Inspect the merged power-plane cutouts before relying on the remaining copper.
