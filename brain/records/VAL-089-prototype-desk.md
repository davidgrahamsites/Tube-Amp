---
id: VAL-089
type: validation
domain: cross-domain
status: documented
updated: 2026-12-27
---
# Work on the electric prototype before measurement

## Decision
FB-469 follows [the T05-K change](VAL-088-u1b-peak.md). Keep four signed tasks. See [each open task](../../plans/renegade-working-prototype/progress.html#work) for its completed check and remaining work. Three circuit tasks, five fit and parts tasks and four drawing and release tasks remain through the purchase decision. Assembly and final tests follow. Leave physical records blank. Do not issue a build or purchase package.

## Circuit trials
- [T05 playing level](../../engineering/whole-amp/return-carrier/playing-level/index.html). Keep the B1 gain parts and K feedback pair. Keep C6 and C9 adjustable. Use 1,198 pF and 780 pF total for the two banks in the next comparison. The 90 modeled sweeps cleared the tone comparison. The low end of the pulse estimate has 88.8 mV of margin. Two direct switched runs stopped before one cycle. The [376 kHz](../../engineering/whole-amp/return-carrier/playing-level/evidence/split/heavier.json) and [424 kHz](../../engineering/whole-amp/return-carrier/playing-level/evidence/split/lighter.json) receiver repeats stopped at the same JFET model. Confirm loaded winding response, polarity, both mute closures, recovery and installed heat.
- [T06 preamp cutoff](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/index.html#backup). Keep controlled turn-on for study. Reject a fixed stronger bleed. The separate gate switch passed three imposed shutdown cases that failed with the two discharge paths lost. The model imposes the command. Check the independent supply, detector, isolation, total delay, device ratings and heating. Preserve stopped cases. Keep mains and winding protection open.
- [T07 spring path](../../engineering/whole-amp/revision-b/reverb-desk/index.html). Count one external R605 in the trial. Leave its board site empty. Check lead fit, restraint and tank drive. A stuck jack contact can request full wet. Check independent mute and loss of command.

## Drawing and parts evidence
Use the [B1 fitted review](../../engineering/whole-amp/revision-b-layout/build-review/index.html) and [evidence register](../../engineering/whole-amp/revision-b-layout/build-review/evidence/CONTEXT.md). The review compares 109 files on three boards. Use the 449-position list for this set. Keep the 291-position K trial, wider supply run and other thermal trials separate. Preserve all 200 extra warnings and the three standard rule results.

The rear wire bend and Power-first installation are trial choices. Use the [five A4 pages](../../engineering/whole-amp/revision-b-layout/build-review/mount-check.pptx) to compare dimensions at full size. Check the scale before use. Do not drill from these pages. Verify clearance to the actual cabinet, tools, harness and hot parts.

Use the [cost coverage](../../engineering/whole-amp/revision-b-layout/build-review/index.html#cost) only to find missing prices and stock. The CNY 741.22 subtotal uses earlier pack prices on 56 of 218 part numbers. Stock was observed at one mainland supplier. No substitute or price is approved. Match the final parts, wiring, grounding, insulation and temperatures before any release decision.

## Check next
Compare the model limits to the [calculation record](../../docs/design-journal/calculations/current-power-packaging.html#fb469-desk) and [journal](../../docs/design-journal/chapters/bottom-power-packaging.html#fb469-desk). Continue the separate circuit and board studies while actual readings are pending. Count T05 only after all [acceptance conditions](../../plans/renegade-working-prototype/tasks.md#ordered-queue) are met.
