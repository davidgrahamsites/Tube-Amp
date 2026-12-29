# Loaded Mable output levels · FB-481

## Inputs
The owner confirmed the [output hookup](../../../../whole-amp/revision-b/mable-output-clips.png) with both probes at 10×. The Rigol CH1 drove 8 Ω and 0. All grounds stayed at 0. P1 and B+ carried the same 49.7 kΩ parallel resistor load and film capacitor. CH1 read P1. CH2 read B+. Both used DC and bandwidth limit on. The [FB-479 input groups](../input-levels/CONTEXT.md) came from separate earlier runs.

## Process
The Scope Link bench owner completed six groups at [500 mV/div](low/CONTEXT.md) and 18 groups at [1 V/div](wide/CONTEXT.md). Each group records drive conditions, range checks and simultaneous displays. Use [the analysis](../../../transformer-sweep/CONTEXT.md) to fit P1 minus B+ within each display. Keep channel raw records separate. No test used an amplifier, DC supply or full drive.

## Outputs
Read the [output and gain report](index.html), [24 groups](results.csv), [85 screen fits](frames.csv) and [final shutdown](wide/independent.jsonl). The earlier [frequency response](../input-sweep/index.html) used 200 mVpp source drive. The [calculation](../../../../../docs/design-journal/calculations/pa-feed-negative-budget.html#fb481) uses the same 1 kHz reference.

## Load stress and compression · FB-482
The 100 mV RMS input was the [ratio check target](../../../../whole-amp/revision-b/loose.html). No part rating was reached or established at this point. The [measured 1 kHz output](results.csv) of 1.4419 V RMS puts about 41.8 µW in the 49.7 kΩ resistor pair. The nominal 2.7 nF capacitor carries about 24.5 µA RMS. These are calculations from the measured sine. See the [worked example](../../../../../docs/design-journal/calculations/pa-feed-negative-budget.html#fb482). Keep the [fixture limits](../../../../component-selection/current-build/1608a-bench-parts.html#powered-mixer-load) separate.

The [DG1022](https://storage.eleshop.eu/files/Rigol_DG1022_datasheet.pdf#page=5) has a nominal 50 Ω source impedance. Compare the measured input and output fundamentals at each level. A reduction in applied voltage with increasing current can mimic compression. Use the 14.57× reference for a 1 dB comparison near 12.98×. Monitor current and waveform distortion as well. A [core approaching saturation](https://www.jensen-transformers.com/wp-content/uploads/2014/08/Audio-Transformers-Chapter.pdf) can draw distorted current before the voltage ratio changes appreciably. The present hookup only observes the output directly. No additional drive was applied.

## Capacitor marking · FB-485
The owner confirmed 2,000 V, matching the [272J2000V marking](../../../../component-selection/evidence/mable-2026-12-26-load-soldered.jpg). The current calculation uses nominal capacitance. No measured result changed. Check the permitted AC voltage at the test frequency separately.

## Human check
Review the two ranges at 200 mVpp. Compare steps 08 and 16 of the wide run. Check the rising and falling results. The scope range changed the harmonic ratio. No precise transformer THD or maximum headroom was established. Keep the existing load at low level. If the formal worksheet needs closing, repeat the winding input reading with its error limits after the output measurement.
