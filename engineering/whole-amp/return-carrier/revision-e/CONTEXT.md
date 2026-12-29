# T05-E input protection trial

The return designer owns one change to [T05-D](../revision-d/CONTEXT.md). Keep the owner's separate hardware and every previous project intact.

## Inputs
Read the [D filter](../revision-d/evidence/sheet-2.svg), [T05-D parts](../revision-d/evidence/intent.json) and [TI TLV9152 section 6.1](https://www.ti.com/lit/ds/symlink/tlv9152.pdf#page=9). Use one more 10 kΩ chip from the R6 trial.

## Process
Keep R1, R2 and C2 on MID_RAW. Insert R17 before U1 pin 5. Route a new input net between R17 pin 2 and U1 pin 5. Keep the two control limitations, other input transitions and temperature checks separate.

## Outputs
Keep the [native study](board/CONTEXT.md) separate from the [checks](evidence/CONTEXT.md). Withhold ordering, fabrication, connection and power.

## Human check
Trace every path from C2.1 to U1.5. Confirm R17 interrupts the old copper. Check that no capacitor bypasses R17. Do not treat this one limit as protection of the whole circuit.
