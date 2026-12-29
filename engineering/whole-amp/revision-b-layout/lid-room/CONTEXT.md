# Main connector and lid review

The Main board owner controls the alternative header locations and local routing.

## Inputs
Use [the original three projects](../boards-review/CONTEXT.md), KiCad 10.0.6, its Connector_Molex.pretty library and the project LoopViz environment. Use the [plug profile](../board-fit/section.json) for a mechanical estimate.

## Process
1. Read panel.py for the vertical part change. Apply forward.py and lid_main.py to the original Main files.
2. Replay with `python3 -B verify_main.py /path/to/kicad-cli /path/to/Connector_Molex.pretty --check`. Compare all 33 project files. Preserve all existing checks and ignored items.
3. Use the KiCad Python interpreter to run `main_readback.py --check`. Check its exit status directly. Keep every numbered terminal and verify both locating holes per header.
4. Run `main_grid.py CACHE --check` and `main_paths.py CACHE --check` in the LoopViz environment. CACHE points to the model directory. Verify the ground return separately.
5. Use trials.py for rejected revisions. Use retire.py only to clear identified successful scratch sets after replay.

## Outputs
Keep the [review project](../access-review/CONTEXT.md) separate from [the evidence](evidence/CONTEXT.md). Store full numerical fields in the external cache.

## Human check
Confirm the 19 moves and 338 numbered pads. Compare C23 and the two adjacent plugs against the drawing. Inspect the latch, wire turn and lid at the real parts before approving a build.
