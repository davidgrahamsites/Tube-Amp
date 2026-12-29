---
id: DEC-024
type: decision
domain: cross-domain
status: selected
updated: 2026-12-28
---
# Retain the Mable MATR0206 for the effects return

## Question and scope
FB-522. Use the received sample for T05 in the electric Renegade. Keep the current loop position between channel controls and the mixer. This choice applies only to the effects loop.

## Options and tradeoffs
Use the measured P1 to B+ half winding and the 8 Ω to 0 winding. Keep the Hammond comparison as history. No additional transformer or stand-alone bench driver is needed to continue this design check.

## Evidence
Use the [35 paired points](../../engineering/scope-link/evidence/2026-12-27-mable/matched-input/index.html) and the [33 sweep readings](../../engineering/scope-link/evidence/2026-12-27-mable/input-sweep/index.html). Follow the [sample fit and results](../../engineering/whole-amp/return-carrier/playing-level/sample-fit/index.html), [resistor check](../../engineering/whole-amp/return-carrier/playing-level/resistor-check/index.html) and [operating levels](../../docs/engineering-reader/prototype-checks.html#mable-required-level).

## Decision and authority
The owner selected the Mable on December 28, 2026. Use one received part. Buy zero. The exact compression point of the loose transformer is optional. Keep both return filter banks adjustable. The owner has not authorized an order, board change, energized test or release.

## Open questions and next check
Confirm phase and installed gain. Check both actual mute closures, stability, startup, overload, protection and recovery against [T05](../../plans/renegade-working-prototype/tasks.md#ordered-queue). The loose test cannot settle distortion, thermal limits or maximum drive.
