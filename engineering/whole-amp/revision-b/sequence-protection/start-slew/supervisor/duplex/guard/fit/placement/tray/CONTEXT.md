# Check the upper tray against the fixed cabinet

Owner: T06 mechanical reviewer. One P1/P3 study for FB-512–513. Keep the delivered Mable cabinet fixed. Larger dimensions and the smaller driver are conditional comparisons only.

## Inputs
Use the preceding evidence/check.json lower boxes, the Revision B cabinet geometry, the mechanical fit register, the original chassis.json and the fitted B1 Main, Power and Reverb footprint profiles. controls.py reads the registered panel and mating JSON. check.py records source hashes relative to whole-amp. Read index.html for orientation, adapter and alternate speaker sources.

## Process
Run `python3 -B check.py` from this folder. volume.py owns the design alternatives. controls.py replays the original lid projections. space.py screens unoccupied volumes. check.py evaluates the combinations and checks the stored results. Run with --record only after reviewing changed quantities and the negative controls.

## Outputs
Read index.html and evidence/fit.json. Keep the 130 × 100 × 40 mm additional bay separate from the earlier installation. The report sets dimensional limits. No layout, cabinet, driver or order changed.

## Human check
Trace the 5 mm tank gap and the 5 mm lid gap at the lower bound. Compare the 436 mm failed raised seat against the 437 mm version at the same driver center. Check the deep speaker and the 167.199 mm pilot control before treating either as a solution.
