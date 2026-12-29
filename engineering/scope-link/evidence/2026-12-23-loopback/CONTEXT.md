# Direct CH1 loopback · 23 December 2026

## Inputs

The owner confirmed the direct BNC cable. Scope Link 1.0 (15) drove only
Rigol CH1 using [this plan](plan.json). The Instek did not power the test.

## Process

A separate scope session captured raw codes and then the LCD during the
timed signal. The [USB log](usb.jsonl) combines the original timestamped
events with a folder label. The first raw frame looked like the baseline.
Exclude that frame from signal analysis. Read each voltage and frequency
from its LCD frame. The first post-test screen request had a USB access
error. Repeat only the screen request after the independent OFF query.

## Outputs

[Measured results](../../setup.html#loopback) and four lossless display frames.
The original records are in ~/Documents/Scope Link Runs/2026-12-23T12-29-25Z-DG1022-loopback/.
Physical evidence covers this signal and normal shutdown only.

## Human check

Compare the values at the top and bottom of the right column in each on
frame. The off frame should show a flat trace and no valid 1 kHz reading.
