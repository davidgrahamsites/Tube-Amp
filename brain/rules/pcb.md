---
id: RULE-PCB
type: rule-set
domain: pcb
status: documented
updated: 2026-12-22
---
# PCB design

Scope: reusable workflow guidance, not evidence of verified circuitry.

## PCB-001
Resolve mounting strategy, off-board connections, package choices and circuit partitioning before layout; keep unresolved hardware assumptions visible.

## PCB-002
Address protective earth, mains, high voltage, heaters, audio and low-voltage controls as physical design concerns. Derive numeric spacing, trace and thermal requirements from the actual design and applicable evidence; no generic safe values are supplied here.

## PCB-003
Review grounding, current paths, mechanical fit and service access against the circuit and enclosure. Retain calculations and review evidence.

## PCB-004
Reconcile PCB connectivity with the reviewed schematic revision; retain DRC results and inspect manufacturing outputs. CAD checks do not establish electrical safety.

## PCB-005
Scope imported guidance to the actual circuit block and topology. Continuous references, deliberate stage/star/bus returns and isolation barriers must be reconciled in one whole-assembly current-path review, including off-board wiring. Record derived numerical limits and evidence separately from reading qualitative rules; generic device examples do not select parts or authorize cross-barrier ground stitching. See the [design-imperative applicability review](<../../Design Imperatives/review/REVIEW.md>) for this project's imported references.

## PCB-006
Place parts that perform one circuit function together. Keep bypass, feedback and current-setting parts close to the device pins they serve. Check the outgoing and return paths on the board view against the schematic before routing. See the [three-board placement review](../../engineering/whole-amp/three-board-layout/layout.html#functional-placement).

## PCB-007
For tube amps, use the [current-loop method](../../engineering/circuit-workflow/tube-amp-design-skill/references/pcb-current-loops.md) before placement and at routing restart. Trace the current loop for each switching state. Include off-board leads, clamp branches and the path back to the source. Mark any shared return, interruption or nearby sensitive loop. Separate voltage drop on shared wiring, near-field pickup and far-field radiation. A circuit simulation supports only the coupling paths it includes. See [VAL-080](../records/VAL-080-scher-radiation.md).

## PCB-008
At layout restart, check [transformer loading and coupling polarity](../../engineering/circuit-workflow/tube-amp-design-skill/references/transformer-coupling.md). Annotate the active turns, connected load, voltage references, winding dots and feedback sense. Include the victim loop, open cable ends and fast return detours. Compare multiple frequencies and loads before accepting a pickup null. Follow [FB-344 on all three boards](../../engineering/whole-amp/three-board-layout/layout.html#fb344).

## Basis and exceptions
Seeded from [the handoff and discussion](../sources.md) and this requested engineering workflow. Record supporting evidence and exceptions as work proceeds. Project-specific values and results belong in [records](../records/CONTEXT.md).
