# Carrier reader

The return carrier reviewer owns the offline reader. The native KiCad files control the design.

## Inputs
Use the [carrier board](../board/CONTEXT.md), KiCad 10 command line, [current calculations](../current/CONTEXT.md) and [proof records](../evidence/CONTEXT.md).

## Process
Run vectors.py with the full path to kicad-cli. Repeat with --check. Render the actual tracks, zone fills, pad shapes, plated holes and KiCad legends. Display each port resistance at its own reference pad. Keep the control logic separate from the generated vectors. Test both desktop and phone widths offline.

## Outputs
Write board-view.js to the evidence folder. Open [the carrier review](../index.html) in the engineering reader. No external connection is required.

## Human check
Select the positive output pin and follow it to L1. Switch to the far side of L1. Confirm the branch to C17 and J3 pin 1. Choose the inner supply plane. Verify the clearance holes around the exposed pad.

## Heat viewer

Run heat_fields.py with the model path and then repeat with --check. Use the same interpreter as the plate model. Preserve the native geometry identity. Read the temperatures at the actual solder input cells. Use tray_map.js for drawing and tray.js for the controls. Run tray_test.cjs with a temporary screenshot path. Check [the 52 cases](../heat.html#map) offline. Each signed gap map uses a separate scale.

## B overlays and C detail

Check the [T05-B maps](../heat-b.html#map) with the four population selector enabled. Use [land_views.py](land_views.py) with the LoopViz environment. Run it again with --check. Verify each [front copper detail](../pads.html#views) against the B and C native files.

## Series input window

Run input_windows.py and repeat with --check. Read both native board seals. Inspect [the two windows](../input-change.html#break). Compare the 1 mm scale with the central copper gap. Use tray_test.cjs with a screenshot folder and either heat-d.html or heat-e.html. Keep the map scripts common. Keep the native inputs and heat data with the correct board.

## F input paths

Use [the F adapter](../revision-f/analysis/board_view_f.py) to export the F geometry and paths. Keep the original reader data separate. Pass the output folder and then A or F to board_test.cjs. Check both screen widths, all pad readings, layer controls and the open pin. Open the [F viewer](../contact.html#board-inspect). Follow C10 through R18 and C11 through R19.

## Installed comparison

Use installed_report.py for the [installed comparison](../installed.html). Check the [combined record](../evidence/installed.json) against the separate return circuit records. Keep continuous runs, short traces and bench evidence distinct.
