# Chassis part geometry

Mechanical integration owns the forms used in the [assembly review](../CONTEXT.md).

## Inputs
Read the maker references in ../drawings and the compact cabinet part reservations. Read the source parts list separately. The 75 W supply selection replaces the former 50 W line. Check the active cabinet choice before using a former line.

## Process
Describe each component in its own right-handed frame in mm. Preserve the mounting datum. Build the metal, insulation and terminals as distinct solids where the drawing supports them. Mark approximations in the model list. Reopen every STEP. Check the full body and selected features. Keep the mechanical study separate from the net list and temperature review.

## Outputs
Write neutral exchange models to ../offboard and model checks to ../evidence. Build a local viewer mesh from the actual reopened shapes.

## Human check
Compare the feet on T1 against the drawing. Count all four slots. Turn over the supply and check both bottom holes. Compare the valve saddle and retainer pitches separately. Do not use a model as a drill jig.

## Refresh the solids
Set PYTHONPATH to the FreeCAD lib directory. Use FreeCAD Python with -B to run factory.py and mesh.py in order. Run collar_check.py in that environment. Use system Python 3 with -B for reservations.py, space.py and outlines.py. Use --save for an intended update. Keep the 66 current comparison and chassis files in ../offboard. Reopen the solids. Check the transformer and the tube retainer against measured parts before using any mounting hole.
