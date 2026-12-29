---
id: DEC-016
type: decision
domain: cross-domain
status: documented
updated: 2026-12-04
---
# Buffered loop approved; expression selector requested

Owner: electrical integration. FB-123 accepts option 1 in the three-path comparison: common SEND and RETURN circuitry in loop and bypass modes, loop before spring reverb, recalibrated dry/wet mixing. The original passive loading need not be reproduced; tone, headroom, noise and consistent mode behavior still require qualification. VAL-041 remains baseline evidence, not validation of the eventual circuit.

FB-124 requires a dedicated reverb expression jack and PANEL / EXPRESSION selector. FB-125 proposes a miniature toggle, matching pedal/knob resistance and debounce. The image establishes appearance only, not pole count, contact rating, dimensions or a selected part. Preserve constant dry, separate reverb on/off control, protected low-voltage pedal wiring and removable rear panel.

On 4 December the owner resolved the upper limit (FB-242). In EXPRESSION mode the pedal replaces the panel knob. Full toe reaches the calibrated full-wet level even with the knob at zero. Heel requests dry. PANEL and an empty expression jack select the knob. Reverb OFF overrides both. This supersedes only the knob-as-maximum part of the November 12 requirement. [Expression-control review](../../engineering/whole-amp/expression-control/expression-review.html#cb450).

No native schematic/PCB change or release follows from this decision record. Next: select the wet-only gain-control method, establish endpoints/taper/pinout and protection, then simulate before native integration and populated fit checks.
