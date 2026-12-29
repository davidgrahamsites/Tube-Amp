# Power diode routing comparison

Board engineering owns the isolated performance checks. Preserve the current [Power file set](../power-review/CONTEXT.md).

## Inputs
Use the verified [separate route](../can-offset/index.html) and the existing [power comparison](../review-heat.html). Check LoopViz and the eight-layer stack. Keep the 220 V restart and control holds.

## Process
Use capture_board.py --capture to replay the selected trial with KiCad 10. Save the change lines only. Use --check to compare both identities. Rebuild only inside a private context. Treat the earlier shared branch as rejected.

## Outputs
Keep the small [measurements](evidence/CONTEXT.md) here. Keep large analysis arrays in the common external cache.

## Human check
Follow both diode leads to the source and the positive pad of C29. Check for common legs. Compare the drop to the screen header and heat at each diode. Keep the same electrical load on both boards.

## Independent C30 feed

Use discharge_board.py --check and discharge_project.py --check for the issued Power study. Keep its board digest separate from the parent Power study. Apply native_thermal.py to the staged board through KiCad Python. Use wide_copper.py --check. Use discharge_mesh.py and discharge_inputs.py with the board cache before discharge_heat.py. Pass target or shielded and pitch in millimeters. Use discharge_report.py and discharge_view.py to read the 107 runs. Run discharge_response.py with each cooling condition, grid and explicit list of load keys. Use discharge_cans.py to collect the 96 port comparisons. Repeat every issued result with --check where offered.

Use [the map](../discharge-heat.html) and [the calculator](../discharge-cans.html) together. Pass --discharge to can_branches_test.cjs and pass a screenshot folder followed by --discharge to reservoir_test.cjs. Test both the older and revised readers after changing a shared control. Count fixed-current and parallel-resistance crossings separately before adding them. Do not combine the matched and independent lead totals.
