# Instrument files

## Inputs
Rigol CH1 settings and Siglent CH1 USB reads during the direct audio sweep.

## Process
Each two-digit number identifies a frequency in ascending order. The suffix
1, 2 or 3 identifies the read. Each PNG preserves a screen. Each binary file
holds the 15,000 unsigned sample codes acquired just before that screen.
The screen and the trace are separate acquisitions.

## Outputs
The numbered JSON files are verified Rigol readbacks. Before and after each
contain both channel states. The baseline and off images bracket the test.
See the [run log](../readings.log) for UTC times.

## Human check
Compare [20 Hz](01-1.png), [100 Hz](08-1.png), [1 kHz](18-1.png) and
[20 kHz](31-1.png). Read CH1 Vmax and Vmin. Ignore the trigger level.
