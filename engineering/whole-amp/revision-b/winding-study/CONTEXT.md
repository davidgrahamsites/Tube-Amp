# Winding heat and current reader

Owner: The Revision B offline reader connects the winding energy and shunt calculations to the engineering report.

## Inputs
Use the winding energy cases and shunt-window.json in ../evidence. Keep the ADC intervals already calculated by the power module. Never acquire a live signal here.

## Process
Run display.py. Recheck each interval and energy sum with --check. The 220 V control uses 512 steps per cycle. For the two high lines show 256 steps after those cases become available. Identify the active resolution next to the line voltage.

## Outputs
Write winding-display.js in ../evidence. The [engineering reader](../winding-heat.html) uses the local scripts and styles.

## Human check
Select 220 V. Move the cursor past the second event. Compare the slow peak at full resolution with the displayed one-millisecond samples. Confirm the +2% result crosses 275 mA during recovery. Check that no comparison can start the amplifier.
