# Read the winding sequence receipts

The winding reviewer owns these numerical results. No recording came from hardware.

## Inputs

Use the [parent calculation](../CONTEXT.md), the seven existing opening-train records and the checked warm circuit cache.

## Process

Keep both sample phases and both winding halves separate. Preserve the original four gain budgets. Compare unrounded readings. Discard temporary sample arrays after their receipts check.

## Outputs

- [Nominal replay](nominal.json) carries eleven 100 ms detector records for each history. The seven original conditions have 28 gain comparisons.
- [Control](control.json) retains the original 2× request in the 220 V model.
- [Limited](limited.json) caps that request at 1.02× with the original baseline.
- [Reduced](reduced.json) starts at 0.98× on the 132 V line and limits the request to 1.02 times that level.
- [Timing](edges.json) compares request markers with the end of the return edge.
- [Tests](tests.json) checks the arithmetic and archive replay. Its synthetic signals have no physical interpretation.
- [Comparison](comparison.json) verifies equal 220 V edge times, power, winding loss and the original third-opening error.
- [Markers](markers.json) records two software holds. The shorter event remains blocked by the full-width rule.
- [Shortened source](width.json) compares the 99.000 ms fall start and 99.040 ms full return against the same 220 V circuit. Keep the additional reference interval separate from the identical end-time comparison.

## Human check

Read the pre-event fundamental power, the third opening and the largest slow and fast indications. Check the signs of every current margin. A fourth opening is the final carried state. No fourth burst occurs in the circuit.
