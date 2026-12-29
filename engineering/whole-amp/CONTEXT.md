# Whole amplifier engineering

Read the [FB-345 whole-amplifier review](design-review/index.html) before resuming T05 or PCB work. Use the [check procedures](design-review/tools/CONTEXT.md) to reproduce the findings. T05 remains active. Placement and routing remain paused.

One job: integrate the original six-tube amplifier, supplies, controls and solid-state spring reverb into the delivered cabinet.
Inputs: ../../Renegade_Codex_Handoff.md, board-plan.json, component-selection evidence and mechanical/fit-register.json.
Process: preserve routed v0.5 drafts; use mechanical for the fixed cabinet envelope, expression-control for pedal requirements, and reverb-600 for the received tank circuit revision. Historical tools are guarded against overwriting native edits.
Outputs: integrated native schematics, PCB drafts, simulations, mechanical evidence and release work orders.
Current reset/relay interface evidence and pending native verification: [control-switching](control-switching/CONTEXT.md).
Panel-pot connector migration and wire/crimp requirements: [harness-integration](harness-integration/CONTEXT.md); derived from circuit nets, with native adoption and physical qualification explicitly pending.
Human check: inspect selected parts and a complete populated assembly against the actual cabinet before fabrication; verify electrical and thermal behavior on the bench before use.

FB-363. Use the [revision B desk work](revision-b/CONTEXT.md) for current electrical changes. Keep layout paused.
