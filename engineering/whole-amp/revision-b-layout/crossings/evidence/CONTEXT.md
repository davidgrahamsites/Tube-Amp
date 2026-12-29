# Crossing evidence

The layout reviewer owns one current set of generated measurements.

## Inputs

Use the boards, spacing rules and component surveys in the [work contract](../CONTEXT.md). The measurement files name the source checksums. Keep original projects out of this folder.

## Process

Rebuild from the parent folder. Use the commands in the work contract. Repeat the checks without write flags. Keep the measurements separate from physical observations.

## Outputs

- [Geometry and current assumptions](comparison.json) supply the [layer choices](layers.js) and [Reverb](bias.svg) and [Power and Control](stop.svg) details.
- Read the KiCad controls for [Main](main-cad.json), [Power and Control](power-cad.json) and [Reverb](reverb-cad.json).
- Read the isolated DB_CH [board check](tap-cad.json) and [resistance comparison](button-current.json). Compare the [original path](switch.svg) and [trial path](trial.svg). Each resistance trial uses an artificial test current. Read the [three-terminal model and threshold replay](delay.json) before combining any measurements.
- Use the [reader](../index.html) for the decision. Keep the scratch copies out of the review projects.

## Human check

Compare the track counts to the unmodified KiCad files. Locate the two BIAS_E vias. Select the first Main layer pair in the reader. Confirm it moves 179 segments and retains both ground planes.
