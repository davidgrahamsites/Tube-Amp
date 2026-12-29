# T05-G fixed control packages

## Inputs
The package study owns the physical pin map. Read [the two-timer positions](../../../revision-b/return-control/evidence/two-timer.json), [the two-timer control list](../../../revision-b/return-control/evidence/parts-two.csv) and the earlier mainland part records. Keep the F signal circuit, connectors, off-board switches, new reference numbers and component placement with the board designer. Use top-view local millimeters with positive X to the right and positive Y down. KiCad supplies the library origin for each pattern. Board coordinates and the chassis transform are outside this module.

## Process
Call package_map.py with package_map() to get a fresh dictionary. Each study reference contains footprint, pad, mpn, code and basis. The pad key translates each source label to a KiCad pad number. Both U10 output labels map to pad 2. The board builder must bind both copper pads. The only local library is [G_Control.pretty](G_Control.pretty/CONTEXT.md).

## Outputs
Read [the package review](index.html) and [the saved checks](evidence/CONTEXT.md). Run verify.py --check with the KiCad 10 Python interpreter and the -B flag. Use --write only to refresh package evidence in this folder. Run python3 -B -m unittest -v test_packages to reject bad mappings. The factory does not edit a schematic, board or buy list.

## Human check
Follow RAW from D1 and D2 pad 2 to the banded ends at pad 1. Check all three BAT54S midpoints. Follow LED1 to LED_RETURN. Confirm the two U10 pad 2 shapes both reach IOUT. Confirm the supervisor CT pins that must stay open. Check the finished board and maker land dimensions before any release.
