# B1 high-line supply review

The supply reviewer owns the simulated voltage and current checks for the Power and Control board. This is a design study. Keep the physical amplifier off.

## Inputs
Use the [mated Power board](../../revision-b-layout/mated-review/power/PowerControl_B.kicad_pcb), [cold source](../power/CONTEXT.md), [wiring](../harness.html), [reservoir ratings](../charge.html) and [original missing-load question](../../../circuit-workflow/rosenberg.html).

## Process
Check native part values and nets before simulation. Keep the two winding settings, loading, start sequence and interruption states distinct. Compare simultaneous terminal voltages on the same circuit. Check the largest results again with a smaller step. Retain model limits, errors and failures.

## Outputs
Use the [review](index.html) for design decisions. Keep compact calculation records under [evidence](evidence/CONTEXT.md). Do not modify any original design, model or test file.

## Human check
Compare the actual C29 and C30 voltage ratings and the C26 temperature curve with the predicted stresses. Verify the actual transformer winding connections, other loads and interlock sequence before relying on the result. No hardware operation follows from this study.

## Reproduce the study

Use Python 3 with NumPy 2, the project KiCad ngspice library and the existing private US1M model cache. Run one script at a time in this folder. Do not use Python optimization. It disables the checks.

1. Run `python3 -B solve.py` to replay the four baseline transients.
2. Run `python3 -B trial.py` for the high-turns comparison and separate precharge reset trial.
3. Run `python3 -B crosscheck.py` to check numerical integration.
4. Run `python3 -B edge.py` to vary the contact edge.
5. Run `python3 -B verify.py` to compare the results with the saved receipt. Review each changed input and all conditional failures before replacing the receipt with `python3 -B verify.py --record`.

The board adapter owns native identity. The supply adapter builds the netlist. The solver obtains traces. The metrics module reduces them. The verifier compares inputs, checks the model bounds and indexes evidence. Store compact data only. Keep the trial separate from the board.
