# Inspect the cabinet wiring

Integration owns the offline wire viewer. Use the model to check the path and the attached readings in the rear view. The geometry checks stay in the [clearance module](../clearance/CONTEXT.md).

## Inputs
Use the saved [paths](../evidence/routes.json), [band locations](../evidence/bands.json), [heater links](../evidence/heaters.json), [wrap check](../evidence/verification.json), branch list, T05 pad locations and the same equipment faces as the clearance checker. Use the existing [cabinet renderer](../../view/project.js).

## Process
Build the display data from the saved curves. Keep calculations in millimeters with rearward Y positive. Reverse Y only for the display. Draw the actual jacket size and the added bands. Show nearby pairs on request. Use inspect_points.py for review coordinates and inspections.js for the seven named views. Read only the supported at parameter. Test every view by button and by direct link. Keep the camera and selection state out of the engineering evidence.

## Outputs
Open index.html locally. Put the generated display data in [wire evidence](../evidence/CONTEXT.md). Use the numerical reports to evaluate a small gap.

## Human check
Select the speaker location. Check monitorA against the speaker. Reset the view. Select J2. Follow both wires at the T05 pads. Check J1102 polarity. Hide the hardware and rotate to inspect the closest pair. Compare the table values with the original engineering receipts. Never measure from a perspective view or cut wire using this report.
