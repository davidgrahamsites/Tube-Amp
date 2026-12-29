---
id: VAL-094
type: validation
domain: cross-domain
status: documented
updated: 2026-12-27
---
# Time the full T06 shutdown path

## Decision

FB-496 follows [the two-clamp trial](VAL-093-return-and-shutdown.md). Use the [fast supervisor](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/supervisor/index.html), [split receivers](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/independent/expiry/index.html) and [series cutoff trial](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/breaker/index.html) for the next design review. Keep 10 µs for qualified supply losses. Check 60 µs as an adverse timing point. Do not use 90 µs for the complete feed. Keep the original boards sealed.

## Evidence

Read the [84 final feed runs](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/breaker/evidence/qualify.json). Both 10 and 60 µs cleared all 22 cases at each setting. At 80 µs one of 22 missed. At 90 µs six of 18 missed. The empty rail produced all seven failures. Compare the [receiver timing](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/independent/expiry/evidence/summary.json) and [backup switch results](../../engineering/whole-amp/revision-b/sequence-protection/start-slew/breaker/evidence/summary.json) using their separate measurement points. The four revised cold starts reached 267.108 V. See the [journal](../../docs/design-journal/chapters/bottom-power-packaging.html#fb496-supervisor) and [math](../../docs/design-journal/calculations/current-power-packaging.html#fb496-supervisor).

## Hold

A slow loss on three rails, a shared stuck-high signal, both switches shorted or failed isolation can defeat the assumptions. The smallest final modeled feed-current margin was 38.5 nA. Keep independent power, power-on reset, starting voltage, physical timing, pulse stress, thermal behavior and leakage open. T06 remains unsigned. No hardware, fabrication or purchase release.
