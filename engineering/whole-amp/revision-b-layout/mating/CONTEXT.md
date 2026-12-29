# J1109 withdrawal trial

## Inputs

Start at the [trial report](index.html). Use the [B1 tray screen](../fit.html#access), [power board](../cad/power/PowerControl_B.kicad_pcb), [pin list](../evidence/power-source.json), [geometry](../evidence/power-geometry.json), [winding map](../../revision-b/evidence/wire-map.json), [spacing rules](../../revision-b/rules/spacing.py), [tray](../fit/trial.json), [China sourcing decision](../../../../brain/records/DEC-023-china-sourcing.md) and [handoff](../../../../Renegade_Codex_Handoff.md#china-sourcing). Follow FB-089 and FB-384. Keep both T1 red ends distinct.

## Process

The connector owner checks one detachable high-voltage joint. The [factory](factory/CONTEXT.md) builds a disposable layout and runs KiCad, mechanical checks and LoopViz. Read the [trace crossings and voltage cases](index.html#stack) before changing layers. Keep the In3.Cu option separate from this patch. Run each job alone. The integration owner controls the active boards, harness, thermal acceptance and status.

## Outputs

Keep the [trial result](index.html), [three-file patch](evidence/j1109.patch), [KiCad receipt](evidence/checks.json) and [model outputs](evidence/CONTEXT.md) together. J1109 and all eight bleed resistors remain fixed. Seven other parts move. This trial changes no active board. Keep procurement, fabrication and power on hold.

## Human check

Verify the exact Phoenix lot, contact order, header offset and row spacing. Compare the plug and wire sweep with a cold mock-up. Check both ends of the alternate diode lead form. Compare the complete assembly and heat study before adopting a layout.

