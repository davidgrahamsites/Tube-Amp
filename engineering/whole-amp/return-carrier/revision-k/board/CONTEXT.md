# T05-K KiCad project

The return board designer maintains this feedback comparison.

## Inputs

Use the [board procedure](../CONTEXT.md), [component assignments](../evidence/identity.json) and [sealed list](../evidence/seal.json).

## Process

Open [T05_Return](T05_Return.kicad_pro) with KiCad 10. Keep the 20 sheets and local libraries together. Retain the H project separately.

## Outputs

Inspect the [schematic](T05_Return.kicad_sch) and [board](T05_Return.kicad_pcb). These files do not release fabrication, connection or operation.

## Human check

Trace the U1 feedback path. R219 (10 Ω) sits on the front. R220 (267 Ω) and C148 sit on the rear. Check C148 pad 2 against the U1 ground via. Check both J3 contacts against the winding before any physical use.
