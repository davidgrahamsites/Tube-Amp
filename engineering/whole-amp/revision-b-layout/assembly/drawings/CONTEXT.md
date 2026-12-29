# Drawing register

Component selection owns manufacturer source links and dimensional evidence.

## Inputs
Use manufacturer drawings and identified catalog pages. Prefer the exact part number. Use the signed part list for design identity.

## Process
Keep package dimensions separate from trial dimensions. Store links, page references and digests where source bytes are available. Mark family-level comparisons. Keep measurements and simulations separate.

## Outputs
Provide the part index and source register to the geometry and HTML adapters. Never store downloaded drawing files here.

## Human check
Check the supply drawing and the dual-gauge tab dimensions against the current data sheets. Check the maximum pin section against the selected hole. Confirm the manufacturer's ordering suffix.

## Trace the part
Use parts.py for the drawing and source lookup. Use reconcile.py for the 573 B1 entries, including the earlier controls, supply and top-entry header. Use --save only to replace the current derived register. Open [the comparison](../coverage.html#changed) to check the original and trial models side by side. Keep the package grade and the individual part identity separate.
