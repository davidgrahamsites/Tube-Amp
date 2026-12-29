# Input sweep and voltage gain for the loose Mable MATR0206

## Inputs
FB-477. The owner confirmed CH2 removed, CH1 tip on 8 Ω and ground on 0. Retain the same parallel load on P1 and B+. The Rigol and scope settings are recorded with the inputs. This sweep matches the [output record](../output-sweep/index.html) from FB-476. Exclude the earlier cross-winding test.

## Process
Scope Link captured 31 frequencies plus two 1 kHz checks. The [offline analysis](../../../transformer-sweep/CONTEXT.md) uses the 100 mV/div CH1 display. Fit each commanded sine, exclude duplicated screens, and divide the loaded differential output at the same frequency by the fitted input. Use the middle 1 kHz gain as the relative level reference. Keep the opening and closing checks separate.

## Outputs
Open the [paired report](index.html), [33 readings](paired-levels.csv), [input checks](input-screen-fits.csv) and [independent shutdown query](independent.jsonl).

## Human check
Inspect the input and output screens at both ends of the band. Check return to 1 kHz, the small trace heights, the 50 Hz interference and the two shutdown readings. Neither phase nor the formal 100 mV RMS acceptance is established here.
