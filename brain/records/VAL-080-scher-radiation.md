---
id: VAL-080
type: validation
domain: pcb
status: documented
updated: 2026-12-22
---
# Circuit radiation and spring pickup

## Claim and revision
FB-342 applies FB-075 to the electric three-board review at CB-451. Keep the placement hold. Review the selected K3 release network separately from the frozen copper. FB-343 carries this lesson into the [tube amp skill](../../engineering/circuit-workflow/tube-amp-design-skill/SKILL.md) and the [layout handoff](../../plans/renegade-working-prototype/new-chat-handoff.html#fb343).

## Method
Integration owns this short L0 source review. Match the author’s embedded video ID, sample each animation, check the loop example and trace the affected paths in the layout and part records. Close the reading when the [source](../../sources/scher-radiation/manifest.json) and [review steps](../../engineering/circuit-workflow/radiation-review.html) can be retrieved from the project.

## Actual result
Read all seven sections. Checked frames from all 42 companion clips. The single-frequency example agrees with the small-loop estimate. No soundtrack, installed noise measurement or emissions result was obtained.

The [current-loop method](../../engineering/circuit-workflow/tube-amp-design-skill/references/pcb-current-loops.md) is installed with the skill. The [installation record](../../engineering/circuit-workflow/evidence/tube-amp-skill.json) maps the project files to the installed copies. All 11 local file and heading links resolve in each copy. The offline handoff led to the layout check, wiring review and calculation at 390 and 1220 pixels. The 52 KiCad boards, schematics, project files and rule files retained their hashes.

The [reader check](../../docs/engineering-reader/evidence/reader-checks.json) passed the four affected pages. The separate Vacuum Tube Fundamentals index points to 43 unavailable audio files in Downloads. All 43 stored transcript hashes still match their manifest.

## Scope and follow-up
Use the [placement review](../../engineering/whole-amp/three-board-layout/layout.html#fb342) when layout resumes. Confirm the coil paths against the selected parts. Check hum and switching noise in the installed assembly.
