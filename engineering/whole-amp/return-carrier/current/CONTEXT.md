# T05 current paths

The board analysis owner maintains this module.

## Inputs
Read [the native project](../board/CONTEXT.md), [the pin map](../evidence/pin-map.json) and [the low-winding junction responses](../evidence/junctions.json). Load LoopViz at the revision in the native receipt. Use a single numerical thread.

## Process
Use cables.py for board identity and tile files. Run signals.py with and without --thin. Repeat with --check. Retain every pad on the selected nets. Keep the distributed ground and supply solutions separate. Keep DC resistance apart from current excitation and thermal conduction.

## Outputs
Save the results in [evidence](../evidence/CONTEXT.md). Store one covariance coefficient per port pair and copper tile. Keep nominal and thin copper distinct.

## Human check
Compare the two left drive pads with the pins in the native schematic. Locate an actual barrel. Confirm the absolute hole positions use mm. Verify the heat integral against the port resistance and currents.

## Plane response

Run rails.py with the cache path and the three fields net:foil:pitch. Use GND and BENCH_15V, nominal and thin foil and a final pitch of 80 µm. Repeat with --check. Read excitation.py for signed switching moments and loss_map.py for their terminal assignment. Use the [separate B calculation](../revision-b/analysis/CONTEXT.md) for the revised board.
