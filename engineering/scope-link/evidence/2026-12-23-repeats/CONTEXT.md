# Direct BNC repeatability check

## Inputs
FB-353 through FB-360. Keep the first [reference](../2026-12-23-sweep/CONTEXT.md)
separate. Save the new runs under Documents/Scope Link Runs.

## Process
Check all frequencies and both output states. Keep partial records out of the
four-run spread. Read the actual scope fields from each capture. Compare the
mean of three readings at each frequency. Keep relative RMS separate.

## Outputs
The repeatability report links the dated raw records. Use comparison.csv
for arithmetic and comparison.png for a quick review. The two saver images
show the Siglent before and after the owner changed its setting. The Rigol
display-check.log records commands and error replies. Check the physical
screen guard separately. Use language.log for the language and output replies.
Runs 1 and 2 used version 1.1 (18). Run 2 failed to switch off automatically
after the last point. The original log and the separate shutdown evidence
must stay together. Use offline-checks.log and offline-20.log to compare
the later build checks. The USB OFF retry tests use a simulated device. See the [setup notes](../../setup.html#screens).

Runs 3 and 4 used build 20. The new batch is numbered 1 and 2 in the app.
Use these four UTC record names in order under Documents / Scope Link Runs.

- 2026-12-23T13-57-23Z-Audio-Sweep-1-42693
- 2026-12-23T14-02-45Z-Audio-Sweep-2-5EEBF
- 2026-12-23T14-21-49Z-Audio-Sweep-1-4ACE8
- 2026-12-23T14-26-56Z-Audio-Sweep-2-A2033

For run 2, the LCD decoder extracted all 93 measurements into partial.csv
from the original screens after the stop. Group each three rows by tone in
lcd.txt. Use analyze.py to regenerate the tables and audit.py to require the
separate shutdown evidence. Leave readings.log untouched. Use the [report](index.html)
for the comparison and the six excluded preflight or partial attempts.
The Finder alias in the records folder points to this report. Recreate it
if replacing index.html changes the file identifier.

## Human check
Read the 100 Hz values in all four records. Compare the maximum minus the
minimum against the spread column. Check 16 kHz and both shutdown flags.
