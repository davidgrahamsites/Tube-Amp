# Drive resistor verification

The component reviewer owns this check for R21, R146, R22 and R145. The board owner controls the design, solver and part approvals.

## Inputs

Use the [China sourcing rule](../../../../brain/records/DEC-023-china-sourcing.md), [source notes](sources.json), [catalog result](catalog.json), [Main geometry](../evidence/main-wide-geometry.json), [pair definition](../evidence/drive-pairs-check.json), [circuit window](../evidence/loss-drive-220-64.json), [Main board](../wide-review/CONTEXT.md) and [saved heat model](../heat/CONTEXT.md).

## Process

Run `python3 -B check.py` in this folder to rebuild the calculations. Run `python3 -B check.py --check` to verify the saved result and report. Keep source dates and the exact suffix with the ratings. Review all changes to source hashes and linked tables. This module reads existing data only. It runs no circuit or heat solver.

## Outputs

Read the [component review](index.html). Use [evidence.json](evidence.json) for hashes, coordinates, branch powers and lead conductance. Use [check.py](check.py) for the formulas. Keep electrical arithmetic, thermal predictions and physical evidence separate.

## Human check

Match the package label to FMP200JR-52-200K. Check four color bands, wire diameter and available bend space. Inspect the current lot record for lead construction. Trace the full branch voltage and half nominal power through both pairs. Check the assumed heat path against the actual assembly before accepting any body temperature. Keep the mainland quote open until seller, count, price, payment and Shanghai delivery are confirmed.
