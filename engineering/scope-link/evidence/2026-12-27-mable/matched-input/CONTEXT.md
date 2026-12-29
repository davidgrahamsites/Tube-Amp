# Matched winding gain · FB-491 and FB-492

## Inputs
The Scope Link bench owner checks the loose Mable MATR0206 on the T05 temporary load. The owner confirmed the [input hookup](../../../../whole-amp/revision-b/mable-input-clips.png) before applying the signal. Put the 10× CH1 probe on 8 Ω with ground on 0. CH2 was unplugged. Retain the 49.7 kΩ pair and the nominal 2.7 nF film capacitor across P1 and B+. The amplifier and power supply stayed out. Pair the [earlier high-side readings](../five-tones/index.html) with the same steps. Review the [original five frequencies](../five-tones/series/schedule.csv) and the [40 Hz and 20 Hz repeat](../five-tones/bass/schedule.csv).

## Process
Allow about nine minutes. Follow the [test program contract](../../../transformer-sweep/CONTEXT.md). The operator confirms the physical leads. Scope Link checks ranges, frequency, level and shutdown. Use CH1 at 200 mV/div, 10×, DC and bandwidth limit on. Capture two displays and two 15,000-sample CH1 records at each of the [35 settings](schedule.csv). The Rigol starts and stops for every point. Use the input fit and compare it with the earlier simultaneous P1 minus B+ fit. Exclude duplicated views within a point. The raw ratios give an independent extraction check on the input. The two winding measurements are sequential.

## Outputs
See the [report](index.html), [all pairs](matched.csv), [summary](summary.csv), [event log](live.log), [final instrument state](after.json) and [separate shutdown query](independent.jsonl). The first six levels check gain against the opening reference. The seventh checks drift. Require all 35 pairs and a confirmed shutdown before publishing the result. This record covers low-level gain compression only.

## Human check
Compare the [1 kHz closing input](1000-7-1.png) and [opening input](1000-1-1.png). Check the independent generator state. Read the limits on the [powered fixture](../../../../component-selection/current-build/1608a-bench-parts.html#powered-mixer-load). Do not treat a generator setting as winding voltage. Do not use the loose winding voltage as a measurement at the amplifier mixer.
