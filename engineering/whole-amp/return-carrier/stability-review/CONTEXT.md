# T05-G local follower stability
Owner: return filter reviewer. Check U1A and U1B with a settled, closed input circuit. Preserve the sealed board and each previous result.

## Inputs
Use [the G electrical identity](../revision-g/evidence/identity.json), [copper](../revision-g/evidence/fine.json) and [seal](../revision-g/evidence/seal.json). Keep the measured transformer and the owner's test setup separate. Use the [TI TLV9152 Rev. B model](https://www.ti.com/lit/zip/SBOMB53) by its recorded hash.

## Process
Run /usr/bin/python3 -B run_review.py --check and /usr/bin/python3 -B controls.py --check here using NumPy and the installed KiCad shared ngspice library. The script reads the TI archive in memory. Use --model PATH for a local exact copy of the .lib. Use --save to replace this module's receipt. Run /usr/bin/python3 -B test_review.py for independent checks without a network connection. The board adapter owns pin mapping and geometry. The solver owns stimuli. The analysis owns the screens.

## Outputs
Read [the report](index.html) and [numerical receipt](evidence/CONTEXT.md). The electrical check has no physical release authority.

## Human check
Trace C4–C6 from EQ_OUT to SUM_LP and C7–C9 from LP_IN to EQMID. Compare the modeled test pad load with the probe before interpreting a margin.
