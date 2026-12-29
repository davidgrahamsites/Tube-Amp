# Recheck U1 on the routed T05-H
The return filter reviewer owns the settled local feedback and response comparison. Leave all sealed schematics and layouts untouched.

## Inputs
Use the [H seal](../feedback-layout/evidence/seal.json), [H copper](../feedback-layout/evidence/copper.js), [initial route estimate](../feedback-layout/evidence/feedback.json) and [G study](../stability-review/index.html). Verify the TI TLV9152 Rev. B archive against the original hash.

## Process
Run these commands in this folder with the installed KiCad library and NumPy. Each simulation reads TI’s archive in memory. Supply `--model PATH` for a local copy of the exact library. Use `--save` only to replace the corresponding result after a reviewed change.

1. Run `/usr/bin/python3 -B nominal.py --check` to verify the baseline and steps.
2. Run `/usr/bin/python3 -B corners.py --check` to verify the tolerances, controls and numerical checks.
3. Run `/usr/bin/python3 -B matched.py --check` to verify the comparison with equal input assumptions.
4. Run `/usr/bin/python3 -B noise.py --check` to verify the resistor-only noise calculation.
5. Run `/usr/bin/python3 -B test_h.py` for offline checks.

[layout.py](layout.py) verifies the sealed inputs and maps parts to nodes. [probe.py](probe.py) owns the TI model adapter and both closed loops. The G study retains ownership of the shared solver and margin calculations. Only the four case scripts write evidence.

## Outputs
Read [the decision](index.html) and [saved comparisons](evidence/CONTEXT.md). This module cannot release hardware.

## Human check
Verify that the alternate resistor values appear only under the R17 control. Compare the highest nominal offset peak with the limiting phase-margin case. Keep the meaning of each stimulus separate.
