# Compact electric cabinet

Integration owns the proposed 383 mm fit. The measured shell stays in the [fit register](../fit-register.json). Keep it unchanged.

## Inputs
Read the [mechanical contract](../CONTEXT.md), the [current electric boards](../../revision-b-layout/build-review/CONTEXT.md), the [upper tray comparison](../../revision-b/sequence-protection/start-slew/supervisor/duplex/guard/fit/placement/tray/index.html) and the [case record](../../../../brain/records/VAL-099-high-line-and-cabinet.md). Use rear-view X to the right. Measure Y from the inner baffle toward the rear. Measure Z from the inner floor up. All coordinates are in mm.

## Process
Read the current boards with the read-only KiCad adapter. Check the placement against the full shell, protected wiring, service sequence and thermal limits. Keep mounting contacts inside their respective groups. Check visible solids separately in FreeCAD. Do not transfer any center to the cabinet.

## Outputs
Keep stable placements and source pointers in layout.json. Put current generated evidence and the editable model in evidence. Read the HTML report for dimensions and holds.

## Human check
Check the actual driver profile, baffle thickness, installed covers and plug bends against the layout. Verify frame support, heat, insulation, vibration and tool access before considering a physical release. No procurement, fabrication, drilling or power authorization follows.
