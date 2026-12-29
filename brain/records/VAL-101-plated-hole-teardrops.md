---
id: VAL-101
type: validation
domain: pcb
status: documented
updated: 2026-12-28
---
# Selective teardrops at plated holes · B1-T

## Decision
FB-517 supplied [the C Labs example](../../sources/clabs/CONTEXT.md). FB-518 requested copper tapers. FB-519 authorized selective placement. Use [B1-T](../../engineering/whole-amp/revision-b-layout/teardrop-review/CONTEXT.md) for the revised trace entries. Preserve the fitted B1 reference and the separate T05 carrier.

## Evidence
Read [the comparison](../../engineering/whole-amp/revision-b-layout/teardrops/index.html) and [the checks](../../engineering/whole-amp/revision-b-layout/teardrops/evidence/CONTEXT.md). KiCad 10.0.6 generated 1,285 shapes in a disposable default trial. The selective layout uses 818 at 548 holes. All three saved projects passed the board checks. The drill commands match B1. The wider schematic check has the same 200 warnings. The [journal](../../docs/design-journal/chapters/bottom-power-packaging.html#fb518-teardrops) links the ring calculation.

## Remaining work
Keep the earlier 17 narrow ground regions open. Check the fabricator’s position and plating limits, the remaining copper rings and the assembly process. No release, manufacturing or operating approval.
