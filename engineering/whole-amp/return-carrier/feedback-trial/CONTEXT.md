# U1B feedback trial
The trial owner maintains a single native KiCad sheet for electrical review. Preserve T05-G. Do not copy this sheet over the sealed board project.

## Inputs
Use the [G seal](../revision-g/evidence/seal.json), [20-sheet G project](../revision-g/board/CONTEXT.md), and [stability study](../stability-review/index.html). The overlay reads the G schematic and adds the trial only.

## Process
Run `/usr/bin/python3 -B verify.py --check` here. The verifier copies the sealed schematic and libraries to a private temporary folder. It exports a native XML netlist and runs ERC before and after replacing just the filter page. [The page generator](overlay.py) owns the drawing. [The verifier](verify.py) compares every original pin and the three new positions against the intended change. Use `--save` only when refreshing the trial. Temporary projects are removed automatically.

## Outputs
Read [the review](index.html). [01_filter.kicad_sch](01_filter.kicad_sch) is an overlay for the G sheet path. It requires its parent hierarchy. See [verification evidence](evidence/CONTEXT.md). No copper or footprints change in G.

## Human check
Trace pin 7 to TP1 and R119. Confirm pin 6 has no direct connection to pin 7. Follow R220 and C148 from pin 6 to GND.
