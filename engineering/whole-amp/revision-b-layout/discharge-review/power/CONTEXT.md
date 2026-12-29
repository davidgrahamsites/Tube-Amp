# Power and Control discharge review

Board integration owns this review candidate.

## Inputs
Use the signed Power project and the independent C30 feed from the can-performance folder.

## Process
Keep all 26 sheets, the local library, the rule files and the filled board together. Check the saved project with can-performance/discharge_project.py --check. Keep both the earlier Power project and the original B1 project intact.

## Outputs
Review the two B_RAW discharge paths and the B_SCREEN and GND changes around D510 and D511. Keep fabrication and power on hold.

## Human check
Follow R546 to the positive C30 pad. Check the short neck and the broad run. Trace R501 back to C29. Check both diode bodies, the plug and the cable in three dimensions.
