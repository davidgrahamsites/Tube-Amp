# Loose Mable input levels · FB-479

## Inputs
The owner kept CH1 at 8 Ω with ground on 0. CH2 stayed unplugged. The 49.7 kΩ and film capacitor assembly stayed on P1 and B+. The generator drove 8 Ω from 0. The loose transformer had no other power.

## Process
Scope Link ran the [input sequence](../../../transformer-sweep/CONTEXT.md) at 1 kHz. The first attempt stopped on a low reading. Retain the [stop log](initial-stop.log), [rejected sample](initial-stop.bin) and [off query](initial-stop-off.jsonl). Exclude the first trace after every step. Use each later trace as a separate record.

## Outputs
Read the [report](index.html), [main steps](levels.csv), [records](captures.csv), [shutdown](independent.jsonl) and [50 mV/div comparison](range/CONTEXT.md).

## Human check
Compare the top signal on the two ranges. Check generator states and raw sample limits. Distinguish level tracking from input to output gain. Keep the loaded output test open.
