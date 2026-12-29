# Reverb B development sheets

Owner: Electrical integration. Describe the development circuit without changing layout.

## Inputs
Use [the spring report](../../spring.html), [K3 circuit](../../control.html) and [archived board](../reverb-reference/CONTEXT.md).

## Process
Run `issue.py` with tag `reverb`. Read the KiCad XML again. Compare every pin, value and package. Inspect the magnified regions again if any sheet changes. Keep the archived drawing separate.

## Outputs
Open `Reverb_B.kicad_sch`. Verify each part and case separately. No board or assembly release.

## Human check
Trace pickup and driver references to NT630. Trace JR6.4 to K3.1 and both series resistors through D341. Confirm that U633 pin 3 gives the fast dry path with pin 6 low.
