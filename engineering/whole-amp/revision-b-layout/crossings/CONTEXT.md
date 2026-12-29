# Current board crossings

The layout reviewer owns the fixed-placement study for [FB-390 and FB-391](../../../../brain/records/VAL-085-layout-restart.md). Budget one desk session. Keep all working schematics, libraries, boards, routing input and heat budgets unchanged.

## Inputs

Use [Wider Main](../wide-review/main/Main_B.kicad_pcb), [Power and Control](../power-review/power/PowerControl_B.kicad_pcb) and [Reverb](../cad/reverb/Reverb_B.kicad_pcb) with the adjacent project rules and library tables. Read the corresponding [Main](../evidence/main-wide-geometry.json), [Power and Control](../clearance/evidence/power-geometry.json) and [Reverb](../evidence/reverb-geometry.json) surveys. Keep the [spacing rules](../../revision-b/rules/spacing.py) and [quiet routes](../routing/preferences.py). Use the [seven wet bias cases](../evidence/loss-wet.json) and the [current model](../current/adapter.py). Follow the [China sourcing decision](../../../../brain/records/DEC-023-china-sourcing.md).

## Process

- Read each board through `board.py`. Measure in board millimeters from the front.
- Compare inner-layer pairs with `reduce_layers.py`. Check two-via paths with `hops.py` and longer detours with `corridor.py`. Use `local.py` for pad data and current, `placement.py` for chip links and `wire.py` for wire pads.
- Use `button_path.py` only for the isolated channel filter trial. Check nearby ground holes with `reference.py` and ground fill with `pour.py`. Use `button_loss.py` for two-terminal LoopViz measurements. Use `switch_copper.py` for a common three-terminal network. Replay the saved threshold tests with `delay.py`.
- Run KiCad through `run_cad.py` and `native.py`. Each case uses its own temporary copy. Keep only the receipts. A board check does not validate the schematic or hardware.
- Generate the four drawings and layer data with `draw.py` and `switch_view.py`. Keep the reader in `index.html`, `reader.css` and `layers.js`.

Run these checks from this folder on the engineering host. Use the project’s Python 3.13 environment with Shapely, sexpdata and LoopViz. Use the installed KiCad 10.0.6 for a fresh board test.

```sh
cache="$HOME/Library/Caches/RenegadeEngineering/current"
python_bin="$cache/thermal313/bin/python3"
export PYTHONPATH="$cache/loopviz/src" MPLCONFIGDIR="$cache/matplotlib"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1
export RENEGADE_READER_DEPS="$HOME/.codex/skills/playwright-skill/package.json"
export RENEGADE_CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
"$python_bin" compare.py
"$python_bin" draw.py
"$python_bin" button_loss.py
"$python_bin" delay.py
"$python_bin" run_cad.py
"$python_bin" -m unittest -v test_crossings
node reader_check.cjs
```

Use `compare.py --save` and `draw.py --save` in that order to replace the geometry results. Use `button_loss.py --run` for 18 new resistance calculations. Use `delay.py --run` after those measurements for the three-terminal and timing tests. Use `run_cad.py --run` to repeat KiCad checks in sequence. Limit the command to one case by adding `main`, `power`, `reverb` or `tap`. The default checks use existing receipts. Review the decision, tables and expected test values after an input change. Run the scoped ICM check from the project root.

## Outputs

Read [the decision and limits](index.html) and [the evidence contract](evidence/CONTEXT.md). Keep 6, 8 and 4 layers for this review. Keep both DB_CH vias. Add no link to the bill of materials. Reopen the comparisons if placement, copper, package, current or spacing changes. Leave release, installed noise, hardware and assembly unapproved.

## Human check

Trace Q632 pin 2 to R637 pin 2 on Reverb. Check the back copper, both vias, Q632 pin 3 and Q632 pin 1 against the overlay. Check the front tap at R304 pin 1 on Power and Control. Confirm the current boards match the recorded checksums.
