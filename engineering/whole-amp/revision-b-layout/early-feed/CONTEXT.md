# C12 alternate discharge path

The Power and Control designer owns the KiCad trials. Use the [separate discharge board](../discharge-review/CONTEXT.md) as the fixed baseline.

## Inputs
Read the [source receipt](../can-performance/evidence/project.json), [passive discharge calculation](../../revision-b/early-discharge/index.html) and [paired rule checks](../pair-rules/CONTEXT.md). The [control study](../early-space/index.html) and [first tolerance comparison](../slot-budget/index.html) explain the earlier drawings.

## Process
1. Use the project Python environment with LoopViz. Run seat.py with an empty external path ending in engineering/whole-amp/revision-b-layout/early-feed. The script prepares a private Power project and read-only library links. It retains the first two route factories as controls.
2. Run kicad-cli pcb drc --format json --severity-all --refill-zones --save-board --schematic-parity on the staged power/PowerControl_B.kicad_pcb. Save drc.json at the stage root. Run kicad-cli sch erc --format json --severity-all on its matching schematic. Save erc.json there.
3. Use the [board set procedure](../board-set/CONTEXT.md) to check, combine and read back the release-disabled trial. Delete only the disposable stage after verification. Preserve the projects and evidence.
4. Replay the earlier designs only for comparison. Use mount.py for Guard and disk.py for Disk. Run identity.py with the Guard project folder, the KiCad CLI path and --check. Run publish_early.py --check. Use publish_slot.py --check with the KiCad CLI path for Disk. The filter schematic is common to all three. Use plot_early.py to check its SVG.

## Outputs
Read [the control records](evidence/CONTEXT.md), [Disk results](evidence/slot/CONTEXT.md) and [the assembled Seat projects](../boards-review/CONTEXT.md). The [local measurements](../channel-space/index.html) use the assembled board.

## Human check
Trace R17 and the three 1 MΩ resistors between C13.1 and C12.1. Verify the 40 mm Power R17 pitch. Use the 3.70 mm by 72.20 mm local H4 center only with the Seat drawing. Keep purchasing, fabrication and power on hold.
