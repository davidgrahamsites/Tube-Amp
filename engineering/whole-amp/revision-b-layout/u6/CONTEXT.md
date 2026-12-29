# U6 current allowance

The supply reviewer owns this desk study. Check one change to the positive supply. Increase the T05 effects return load on U6. Leave the existing U7 load in place. The B1 integrator owns board changes and release decisions.

## Inputs

Read the [B1 heat contract](../heat/CONTEXT.md), [supply decision](../../revision-b/aux.html), [carrier allocation](../../revision-b/aux.html#bridge) and [source contracts](../../revision-b/control/CONTEXT.md). Use the current records listed in [capture.py](capture.py). Use the [carrier pilot](../../revision-b/evidence/carrier-load.json) for the waveform and [direct supply cases](../evidence/carrier-supply.json) for the independent check. Keep [fixed increments](trials.json) separate from the existing allocation and the owner's bench work. Use China sourcing under [DEC-023](../../../../brain/records/DEC-023-china-sourcing.md).

## Process

Allow a few seconds with Python 3.9 or later. Use the standard library. Start here for a repeat.

1. Run `python3 -B assess.py --verify` in this folder. Check the saved inputs and outputs.
2. Run `python3 -B assess.py` only to replace this study's evidence after an input change. Update the authored report against the new results.
3. Run `python3 -B -m unittest -v test_assess`. Run the scoped ICM check from the project root.
4. Read the report offline at desktop and phone widths. Check the equations, local links and tables.

The input adapter in [capture.py](capture.py) checks the source hashes. [study.py](study.py) matches rows and projects one current change. [cases.py](cases.py) reconstructs driver demand and collects extrema. [direct.py](direct.py) compares the separate rectifier runs with the projections. [assess.py](assess.py) records the comparison. Run no circuit or field solver here. Keep this folder independent of the board generators and upstream evidence.

## Outputs

Use the [report](index.html) and [evidence contract](evidence/CONTEXT.md). Preserve failed rows. Keep model results separate from bench readings. Hold fabrication and power.

## Human check

Trace the positive load in row 61 from U6 back to the source. Count the effects return allowance once. Compare the positive raw floor with the U6 regulation check. Inspect the hottest junctions in row 102 under both cooling conditions. Confirm the final measured load, wiring and heat path before changing the allocation.
