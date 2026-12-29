# T05-G low-voltage control carrier

The return board designer owns the separate T05-G study. Keep the three amplifier projects and the owner's test assembly independent.

## Inputs
Use the [T05-F drawing](../revision-f/CONTEXT.md), [two-timer control netlist](../../revision-b/return-control/pin-table.html), [control packages](packages/CONTEXT.md), and [proposed feed](../../revision-b-layout/carrier-feed/CONTEXT.md). Keep K1 to K4 and the four remote contacts distinct.

## Process
Use intent_g.py to translate the source names. Keep J1 through J5 and J7 functions. J6 takes the MATCH contact. Compare the four VP capacitors and U5 with the previous three capacitors and D1. Keep five VA capacitors separate. Preserve the 6.5 µH left bridge pair and the right input ground connections. Work in the external carrier-g folder. Verify native pads, copper and circuit identity before issuing a study.

## Outputs
Open the [drawing reader](index.html), [native board project](board/CONTEXT.md) and [study records](evidence/CONTEXT.md). See the [board finder](reader/CONTEXT.md) and [start and stop comparison](transitions/index.html).

The drawing, board and evidence remain development material. No physical test, purchase, assembly, fabrication or energizing permission follows from these files.

## Rebuild the development files
Use a new carrier-g folder outside the project. Run sheets_g.py with that folder. Run measure_g.py with KiCad Python after the library files exist. Export the KiCad XML netlist to request.xml, all severity ERC to erc.json and all schematic SVGs to pages. Run electrical_g.py. Run arrange_g.py with the folder and both. Use fixed_g.py and kernel_g.py. Run routes_g.py with both and the built-in priority. Run detail_g.py and refine_g.py. Keep the reviewed fine.json as the geometry reference.

Use native_g.py with the folder, fine and --marks under KiCad Python. Refill the zones. Save the refilled board. Request full DRC with schematic parity. Use verify_board_g.py on the saved board. Export front and back copper, mask and paste to separate black-and-white SVG files in plots. Check the plots with windows_g.py. Use seal_g.py with --replay, the KiCad CLI and KiCad Python paths for an independent repeat on a temporary copy. The installed set rejects replacement.

## Human check
Find R18 and R19 upstream of K3 and K4. Trace each PARK return on both sides of each device. Verify J6 pad 1 reaches M_SEND and pad 2 reaches Mwire. Inspect U5 pins 5 and 6 and the optical LED chain. Check the hot current and startup holds before any change to the test article.
