# Off-board STEP parts

Mechanical integration owns this generated set.

## Inputs
Use the package definitions in [hardware](../hardware/CONTEXT.md) and the drawing register.

## Process
Replace the current part by name after shape and dimension checks. Keep old library lead lengths in the evidence only.

## Outputs
Use the STEP solids for the bench layout and the [hardware viewer](../view/hardware.html). No tool paths, drilling or purchase release.

## Human check
Open the 193D and 372JX separately. Measure overall height and mounting slot spacing. Check that no wire length is implied by an exit feature.
