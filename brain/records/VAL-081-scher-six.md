---
id: VAL-081
type: validation
domain: cross-domain
status: documented
updated: 2026-12-22
---
# Six lessons for layout and signal checks

## Claim and revision
FB-344 applies SRC-015 to the paused electric Renegade layout and to T05. Continue the FB-342 and FB-343 current-loop review. Keep T05 open. No physical circuit change, measured performance or board release is claimed.

## Method
Integration checked six source files against one Git revision. Read the [source manifest](../../sources/scher-six/manifest.json) and [application to all three boards](../../engineering/circuit-workflow/six-lessons.html). Check the reusable method against the installed package and the selected circuit. Replay the saved tone, four historical transient records and the CB-496 reference. Test sampling, convolution and input rejection with controlled examples. Check the [calculation narrative](../../docs/design-journal/calculations/scher-sampling.html) against the run.

## Actual result
Both [skill copies](../../engineering/circuit-workflow/evidence/tube-amp-skill.json) passed. The 7 files match and all 16 internal links in each package resolve. The [restart check](../../engineering/whole-amp/three-board-layout/layout.html#fb344) retains the selected 4 Ω feedback tap before S3. The 52 saved board, schematic, project and rule files kept their hashes.

The [application record](../../engineering/circuit-workflow/evidence/six-lessons-checks.json) covers the checks and limitations. The [signal record](../../engineering/whole-amp/simulation/signal-checks/results/summary.json) passed 8 numerical cases. All 12 software tests passed. A naive equal-row mean understated the heavily clipped historical case by 14.33%. The existing time-weighted power calculation was correct. The new ideal filter calculation agrees with the saved small-signal response within 0.007 dB at the three named tones. No TI or full-amp model was rerun.

Both offline walks passed at 390 and 1220 pixels. The planner passed nine cases per width. The [reader run](../../docs/engineering-reader/evidence/reader-checks.json) has one earlier failure. The old tube course index points to 43 absent local audio files. Its 43 saved transcript hashes still match.

## Scope and follow-up
Use the [one-probe checks](../../engineering/whole-amp/simulation/signal-checks/index.html#bench) with the disconnected sample. Keep phase, analog source distortion, tank response, feedback polarity and installed noise open. Use actual timestamps and check step convergence on subsequent circuit runs. Record the spring response only after identifying the specific tank, load, lead placement and acquisition path.
