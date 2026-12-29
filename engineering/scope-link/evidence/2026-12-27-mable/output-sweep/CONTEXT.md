# Output sweep of the loose Mable MATR0206

## Inputs
FB-475 and FB-476. The operator confirmed the [loaded connection](../../../../whole-amp/revision-b/loose.html#output-hookup). Both scope channels use 10×, DC, bandwidth limit and 500 mV/div. The load stays across P1 and B+. Only the Rigol red lead remains on 8 Ω. Both ground clips and the generator return go to 0.

## Process
Scope Link used the [transformer sweep](../../../transformer-sweep/CONTEXT.md) and the recorded [schedule](schedule.csv). Record each generator [readback](readings.log) before the screen captures. Fit the simultaneous CH1 minus CH2 display at the commanded frequency. Keep one copy per unique display in the means. Preserve each capture in the archive.

## Outputs
Read the [interactive result](index.html), [summary](output-levels.csv), [individual checks](screen-fits.csv) and [separate shutdown reading](independent.jsonl). This result describes the loaded output with a fixed generator command. It does not measure the actual drive at each point.

## Human check
Check the opening, middle and closing 1 kHz screens and readbacks. Inspect the 20, 25 and 50 Hz records for duplicate frames and pickup. Confirm both outputs off before changing to the input setup. Use the actual input at each frequency to calculate gain.
