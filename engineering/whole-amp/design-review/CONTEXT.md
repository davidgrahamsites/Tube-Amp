# Whole amplifier review

Owner: electric Renegade integration. Task FB-345. Review the design and the evidence. Preserve active CAD and the PCB hold.

## Inputs
Read the [active build](../../../BUILD_VARIANT.md), [requirements](../../../Renegade_Codex_Handoff.md), [T01 to T18](../../../plans/renegade-working-prototype/tasks.md#ordered-queue), [material map](../../../brain/catalog/WORKSPACE.md), [tube amplifier skill](../../circuit-workflow/tube-amp-design-skill/SKILL.md) and [signal checks](../simulation/signal-checks/index.html). Use the 600R-1 circuit, three-board drafts, current parts, mechanical register and the latest individual experiments. No single release spans those inputs.

## Process
Review the electric design at 120 V and 220 V. Run read-only native checks. Compare the circuits, real current paths, harness and order records. Check critical numerical assumptions and application of the six lessons. Link legacy results to the correct revision. Keep engineering claims separate from physical evidence. Scope is a large cross-domain design review. Automated work covers file, rule, calculation and model checks. The owner and competent reviewers supply physical evidence.

## Outputs
Use [the review](index.html). The [tools](tools/CONTEXT.md) own reproducible checks. The [evidence](evidence/CONTEXT.md) records the results. Close the review when each prototype task has an evidence-based disposition and each blocker has a named check. This does not close an implementation task.

## Human check
Trace the output feedback takeoff and the K3 release loop across the circuit, boards and installed wiring before any release. Confirm the receiving tank, real transformer terminals, protective earth and harness clearances separately.
