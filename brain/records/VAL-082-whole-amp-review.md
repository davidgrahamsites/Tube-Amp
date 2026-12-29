---
id: VAL-082
type: validation
domain: cross-domain
status: documented
updated: 2026-12-23
---
# Whole-amplifier review against the updated circuit and tube amp skills

## Scope

FB-345 applies the FB-342 to FB-344 methods to the electric Renegade. Read the [whole-amplifier review](../../engineering/whole-amp/design-review/index.html). It assesses T01 to T18 and maps the 20 evidence areas from the seven design-imperative files. The four existing sign-offs keep their original scope. Keep T05 active. Preserve the PCB hold.

## Checks and result

Use the [review verification](../../engineering/whole-amp/design-review/evidence/verified.json), [source and method contract](../../engineering/whole-amp/design-review/tools/CONTEXT.md) and [evidence list](../../engineering/whole-amp/design-review/evidence/CONTEXT.md). The original 600R-1 master, three-board drafts, purchasing records and successive model trials do not represent one released assembly.

KiCad 10.0.6 found 171 open items, 2 PowerControl electrical errors and 319 pair warnings. Reverb has no matching board schematic. The separate 600R-1 earth partition passed eight logical checks. Shared pickup impedance, the relay release circuit, the plate bank and restart detector, panel faults, service space and harnesses need work. The site recount after JR4 omission is 200 listed, 19 omitted and 30 held. The old harness and panel still specify an audio pot for RV602.

The one-stage 20 dB trial uses 4.99 kΩ fixed and 2.861 kΩ trim at R909. Reusing the earlier 1.680 kΩ setting would raise ideal U901 gain by 14.68%. The new 30 transient runs include eight time-step controls and two 20 Hz runs. All four ±5% timing pairs missed the 20 kHz window. With other part limits and assumed drift, the lower ±2% case missed. Both selected ±1% cases stayed inside. Neither part selection nor production yield is established. The 20 Hz calculation gives 0.660 A peak magnetizing current for an assumed 0.10 H. The average bridge and linear winding cannot establish current limiting or saturation.

The older 1,944 feedback cases, two warm low-line ratings, 64 cold starts and saved fault records were checked against their own revisions. Both nominal selector settings and 42 single-contact states were reproduced. The 235.4 V point remains a dynamic test gap. Across 504 older cable models, the two-frequency screen missed two full-band excursions. All eight signal replays and 12 analysis tests passed. The [journal](../../docs/design-journal/chapters/composite-return-feasibility.html#fb345) and [calculations](../../docs/design-journal/calculations/pa-feed-negative-budget.html#fb345) explain the choices.

## Limits and next action

The original Diodes US1G text was unavailable. Independently transcribed model parameters reproduced the complete portable nominal CB-495 circuit hash. Two vendor library hashes matched. The old tube course has 43 missing recording paths. All 43 transcript hashes match.

Keep the amplifier disconnected. Follow the [loose Mable sequence](../../engineering/whole-amp/design-review/index.html#bench). Use the actual load and gain to revisit the filter, winding and bridge. Check both mute switches independently. No CAD edit, order, instrument command, hardware result, fabrication or commissioning approval arose from this review.
