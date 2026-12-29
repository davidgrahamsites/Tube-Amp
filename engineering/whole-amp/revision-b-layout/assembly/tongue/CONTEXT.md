# Main board contact trial

Integration owns this alternate Main layout in the [assembly study](../CONTEXT.md). The B1-T reference stays unchanged.

## Inputs
Read Main B1-T from the review folder, the panel contact assignment, control terminal list and the EDAC drawing. Use the measured board transforms in the cabinet study where available. All new measurements are design targets.

## Process
Retire the nine front-panel headers. Keep each connected copper endpoint. Extend Main to reach J901. Route and check each control against the saved pin map. Keep existing high-voltage design rules. Test the trial with its own KiCad project and retain the negative cases.

## Outputs
Keep the Main trial, contact list, KiCad checks, 3D review and mechanical fit separate from the baseline. Do not publish manufacturing outputs.

## Human check
Trace RV7 in reverse order to the correct terminal. Compare both contact faces with the socket drawing from the insertion side. Look for a reversed card or one-position offset. Check the blade key, stop, mounting supports, metalwork and plating. Hold power and fabrication.

Rerun export.py with KiCad Python after changing either side of the Main and panel connection. The [batch comparison](../index.html#quantity) checks the paired revisions and the terminal assignments.
