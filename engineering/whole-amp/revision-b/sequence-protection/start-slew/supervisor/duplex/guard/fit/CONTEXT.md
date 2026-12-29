# T06 • Compare the LRS cases

Owner: Mechanical fit reviewer. One bounded P1 and P3 check for FB-511. Leave the authoritative cabinet and hardware records unchanged. No purchase, machining or board approval follows.

## Inputs

Read the frozen Revision B cabinet.json solids, fit/cabinet.py, fit/envelopes.py and the two manufacturer dimension drawings cited in index.html. Use the rear view in millimeters. X points right, Y rearward from the baffle and Z up from the floor. The proposed local orientation keeps the terminal end left. Keep the 155 mm cover and 160 mm edge separate.

## Process

Run `python3 -B fit.py` here. The script compares the earlier rear envelope and right-side control with the larger supply. It also scans a bounded 1 mm grid. Use --record only after reviewing changed input hashes or results.

## Outputs

Read index.html and evidence/fit.json. Keep dimensions for the terminal guard, bracket stack, heat source classification and local cover profile open.

## Human check

Compare the 55 mm base screw pitch with the different edge offsets on page 4 of each manufacturer drawing. Verify the 15 mm trial drop independently of the 10 mm change in screw row. Keep wire, vent, motor and pull-out space unresolved.
