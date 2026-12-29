---
id: VAL-090
type: validation
domain: cross-domain
status: documented
updated: 2026-12-27
---
# Recover T05 switching and T06 power results

## Decision
FB-470 follows [the prototype review](VAL-089-prototype-desk.md). Use the [new pulse results](../../engineering/whole-amp/return-carrier/playing-level/recovery/index.html) and [preamp results](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/recovery/index.html) for engineering decisions. Preserve all original attempts. These are changes to the simulation models. No change to the released parts, wiring or board drawings follows.

## T05
Keep C150 at 22 pF. Preserve R219 at 10 Ω and R220 at 267 Ω on K. Use the [trial settings](../../engineering/whole-amp/return-carrier/playing-level/recovery/evidence/summary.json) for the next fitted comparison. Set effective C4 through C6 to 1,198 pF and C7 through C9 to 780 pF, including modeled board capacitance. Leave C6 and C9 marked FIT. Do not fit a 780 pF part at C9.

The common-flux equations retain the winding terminals, feedback and protection components. The rejected first implementation reversed reflected current. Both reference choices now match the original loaded circuit. The diagnostic control without C150 is excluded. At 5 ns the minimum margins across cycles 14 through 18 are −443.44 mV at 783 pF, −93.30 mV at 781 pF and +82.46 mV at 780 pF with the heavier load. The 780 pF lighter load has +684.88 mV. The complete circuit confirms both 780 pF trials at 10 ns. The heavier full circuit also clears at 5 ns.

## T06
Keep the 10 mΩ series fault in cases 10, 22 and 34. Read the sense voltage through an ideal copy for cases 60, 61 and 62. Use the [replay map](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/recovery/evidence/summary.json) to trace all 42 previous stops. Controls and targeted relative precision checks passed. The extra all-tight experiment stopped in 14 cases. Keep those results separate. The independent gate shutdown is still a proposal. The three double-loss failures in the original circuit remain valid.

## Handoff
Read [the journal](../../docs/design-journal/chapters/bottom-power-packaging.html#fb470-recovery) and [calculations](../../docs/design-journal/calculations/current-power-packaging.html#fb470-recovery). No additional sign-off on the [prototype plan](../../plans/renegade-working-prototype/progress.html#work). Confirm the actual transformer, mute contacts, transient recovery, shutdown controls, ratings and thermal limits. Keep the purchase, fabrication and power holds.
