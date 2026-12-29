# Fit the horizontal LRS-75-24 inside the fixed combo

Owner: T06 mechanical reviewer. FB-512 and FB-513. One P1/P3 dimensional trial, separate from the previous study. No cabinet, board, order, tooling or hardware change.

## Inputs
Use the parent evidence/fit.json case dimensions. inside.py reads the Revision B evidence/cabinet.json lower solids and fit/envelopes.py. Retain the common Cajun109 holder for all baseline cases. Read the manufacturer links, tank orientation and cabinet limits in index.html. The trial uses millimeters with X right, Y rearward and Z up from the rear-view lower left on the baffle. trial.py owns the new coordinates.

## Process
Run `python3 -B trial.py` here, then `python3 -B draw.py`. Both compare against saved output. Use --record on each only after reviewing changed inputs and controls. Compare lower-case clearances separately from inherited tray conflicts. No external libraries required.

## Outputs
Open index.html. evidence/check.json records the bounded survey, changed parts, nominal and adverse gaps, thermal distances and pull paths. evidence/model.svg is a review view. It has no tooling role.

## Human check
Compare the updated 29 mm plug path with the first overlap. Trace the bank holder through withdrawal before checking driver access. Review actual motor, fuse and capacitor heat, ventilation, guard and support requirements before moving the trial forward.
