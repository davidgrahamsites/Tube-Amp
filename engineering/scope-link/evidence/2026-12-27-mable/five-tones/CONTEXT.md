# Low-power compression screening · FB-486

## Inputs
The owner requested five frequencies on the loose Mable with the [FB-481 hookup](../../../../whole-amp/revision-b/mable-output-clips.png). Keep the confirmed 49.7 kΩ load and the nominal 2.7 nF capacitor marked 272J2000V on P1 and B+. Keep the amplifier and DC supply disconnected. Use CH1 on P1 and CH2 on B+. Keep both grounds on 0. The generator drives 8 Ω from 0.

## Process
Scope Link owns the instrument commands. The [capture and analysis instructions](../../../transformer-sweep/CONTEXT.md) include the guard checks. The [first pass](series/CONTEXT.md) paused the last two frequencies at 710 mVpp for a rise above the small reference. After review, the [repeat](bass/CONTEXT.md) compared the same frequencies against a second reference. The test ceiling was 1 Vpp High Z. Do not apply this choice to a different load or a powered amplifier.

## Outputs
The [report](index.html) uses 250 µs/div at 1 kHz, 1 ms/div at 200 Hz, 2.5 ms/div at 82 Hz, 5 ms/div at 40 Hz and 10 ms/div at 20 Hz. The [fit sensitivity check](sensitivity.csv) compares alternate widths and a 50 Hz nuisance term. The first and repeat runs have separate logs and shutdown records. The full set contains 45 groups with 90 screens. Four second views duplicated the waveform pixels within their group.

## Human check
Inspect the rising and returning voltages. Check both channels for clipped peaks. Compare 40 and 20 Hz against the opening, closing and 500 mVpp settings. The change describes the source and transformer together. To separate transformer gain, measure 8 Ω to 0 at the matching drive levels. The current captures do not establish maximum clean level.
