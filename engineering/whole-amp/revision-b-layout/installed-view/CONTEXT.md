# Board current and heat views

Own display data for the board checks. Keep the electrical and thermal solvers in their engineering modules.

## Inputs
Read the [combined set](../installed-heat/CONTEXT.md) and the separate [film bank calculations](../film-heat/CONTEXT.md). Verify the native inputs before exporting each view.

## Process
Use the LoopViz environment. Read the circuit sources for each load. Compare signed network losses, including both bridge paths, with the checked assemblies. Use the heat field files only with matching board hashes.

## Outputs
Keep the compact [display inputs](evidence/CONTEXT.md) separate from the page and controls. Keep full resolution calculations in the external cache.

## Human check
Select BRK_OUT on Power. Check the active layer, the current paths, both ends and the resistance. Compare the row for the selected load with the calculation. Confirm the baseline and trial drawings have different identifiers.

## Three installed layouts
Use `audio_export.py MODEL heat --check` for the direct return with the wider +15 V trace. Run `node thermal_test.cjs CACHE` with the project reader dependencies. Verify 48 maps, 288 face grids, 46,545 land results and 80,016 heat-flow tiles per layout. Use [the capacitor comparison](../installed-heat/reservoir.html) to separate board and case temperatures.
