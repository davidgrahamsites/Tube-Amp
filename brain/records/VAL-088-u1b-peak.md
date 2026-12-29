---
id: VAL-088
type: validation
domain: pcb
status: documented
updated: 2026-12-27
---
# T05-K feedback and C148 review

## Scope
FB-466 follows [VAL-087](VAL-087-u1b-board.md). Use the [T05-K native project](../../engineering/whole-amp/return-carrier/revision-k/board/T05_Return.kicad_pro) for the next return study. Preserve the H and G controls. Keep the B1 boards and the owner's loose transformer separate.

## Decision
Use 10 Ω at R219 and 267 Ω at R220. Keep R17 at 10 kΩ for input current limiting. Keep C148 at 2.2 nF and leave its lands unchanged for the reflow trial. The [board comparison](../../engineering/whole-amp/return-carrier/revision-k/index.html) gives the part codes and native checks. The 267 Ω resistor already appears at four other positions. The 220 Ω alternative had more U1B phase margin and slightly higher peak output current. The single change at R219 reduced the phase margin to about 50° in the comparison case.

## Evidence
Read the [paired response](../../engineering/whole-amp/return-carrier/feedback-response/index.html) and [journal calculations](../../docs/design-journal/calculations/current-power-packaging.html#t05-k-peak). With nominal parts, the original positive 10 mV offset gave 21.005 mV on H and 11.104 mV on K. The two-sign H maximum was 21.006 mV. The lowest U1B phase margin rose from 56.219° to 63.302°. U1A fell from 60.166° to 59.187°. Both cleared 45°. The nominal peak current at pin 7 during the bias feed step rose from 381.39 to 392.89 µA. All 72 case descriptions matched the K board. The simulation checked 144 loops and 432 signed steps. These checks start at steady bias.

Use the [Samsung comparison](../../engineering/whole-amp/return-carrier/c148-review/index.html) for the distinction between the older family dimensions and the later reflow guidance. The retained lands miss the older nominal dimensions. Both narrower alternatives reduced the minimum terminal overlap from 0.0700 to 0.0575 mm² in the sampled cases. Keep the stencil, paste, placement, actual joints and mounted temperature open.

## Limits
Follow [overall progress](../../plans/renegade-working-prototype/progress.html) for FB-468. T05 remains open. Require the loaded 1 kHz transformer reading and actual closure timing of both mute switches. Finish the playing-level, startup, overload, switching and thermal checks on the selected design. No hardware validation or purchase, fabrication, connection or power approval.
