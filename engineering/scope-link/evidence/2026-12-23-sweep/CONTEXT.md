# 23 December 2026 · Direct BNC audio sweep

## Inputs

[DC setup](dc.png) and [original instrument records](readings/CONTEXT.md).
The owner connected CH1 to CH1 and selected DC coupling. The Instek, amplifier
and T05 had no part in this test.

## Process

The [sweep helper](../../sweep/CONTEXT.md) stepped the Rigol, verified readbacks,
adjusted the Siglent and saved three pairs of records at each step. One busy
screen read recovered at 13:08:58 UTC. No frequencies were skipped.
The LCD transcription in lcd.txt uses Hz and mV. Each line starts with the
requested frequency. It then gives Vmin, Vmax and scope frequency three times.

## Outputs

[Chart](sweep.png), [summary](sweep.csv), [93 readings](captures.csv),
[run log](readings.log) and [method](../../setup.html#sweep).
Display commands and replies are separate from the amplitude readings.

## Human check

At point 08, check −98 and +100 mV. At point 18, check −100 and +104 mV.
Check the two output flags in readings/after.json and compare readings/off.png.
