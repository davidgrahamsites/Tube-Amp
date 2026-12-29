# T06 twin shunts • FB-487

Own a bounded trial of one additional depletion shunt on the existing common receiver. Keep the one-shunt baseline unchanged.

## Inputs

Use the paired voltage sensors in ../../sense-audit/pair.py, the one-shunt receiver in ../guard_trial.py and their existing ngspice runtime. Use the single jammed shunt in ../../sense-audit/evidence/pair.json as the adverse control. Read the device limits and assumptions in index.html.

## Process

Use the same Python 3.13, NumPy and shared ngspice as the parent study. Run each command in this folder.

1. Run `python3 -B twin.py 0`.
2. Run `python3 -B twin.py 1`.
3. Run `python3 -B seven.py`.
4. Run `python3 -B release.py`.
5. Run `python3 -B verify.py` to compare results with the retained summary. Review any changed values before accepting a new receipt with `python3 -B verify.py --record`.

The twin adapter replaces only the receiver drain paths and their capacitances. The seven-case factory changes bleed count and samples phase. The release factory extends two starts. The checker owns acceptance and receipts. Keep generated data in evidence/.

## Outputs

Read index.html for the decision. Read evidence/summary.json for counts and checksums relative to start-slew/. Keep the switch model and source power provisional. This module does not select a physical part, change a board or authorize a test.

## Human check

Compare the two open-branch directions at six bleeders. Compare the 100 ns and 25 ns results at seven bleeders. Confirm the 150 µs miss at six and the small reserve at seven. Check that the forced refresh remains a failure.
