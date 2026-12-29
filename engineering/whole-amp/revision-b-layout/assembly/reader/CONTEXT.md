# Assembly reader

Integration owns the engineering review. Keep calculations, browser controls, the drawing adapter and output pages separate.

## Inputs
Read the current KiCad exports, register, drawings and saved results in ../evidence. Use the retained pilot comparison and the proposed allocations. Read the engineering document standard.

## Process
Resolve every design tag and current model. Match the controlling drawing and its evidence grade. Keep the current board separate from the proposed board. Show the permanent fabrication and wiring holds. Render equations with the local KaTeX files.

## Outputs
Rebuild the assembly review, parts index and harness schedule. Keep generated page data in ../evidence. Overwrite each output in place. Read the sites directly from disk.

## Human check
Find C150 on Main. Confirm the air and lead length warnings. Compare the U5 trial with the source board. Select the input and compare the center return key. Check that the proposed changes earn no hardware credit.

## Reader checks
Use rebuild.py to join catalog.py, directory.py, coverage.py, loom.py, fit.py, seating.py, press.py and overview.py. It checks source hashes, the active parts and derived data. Use `python3 -B rebuild.py --save` to update. Run it without the flag to verify. Check all desktop pages with ../view/verify.cjs. Run links.py after the viewer receipts. Both accept --save. Keep the vocabulary key and the local KaTeX renderer. Check the J902 drawing and the temporary U210 scope by eye.

Use run_sizes.py to check quantities for one, five, ten and twenty amplifiers. Match both current board hashes to the 13 Main edge contacts and the 30 panel terminals. Count only the 27 earlier wires from J1011 through J1019. Keep the three RV602 terminals separate.
