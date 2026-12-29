# T05 return choke and switch limits

The return parts reviewer owns this offline comparison. It covers the powered return on the electric prototype. The signal owner handles new calibration and circuit simulation. Keep the owner's loose transformer readings separate.

## Inputs
Use the [saved load](../evidence/carrier-load.json), [two comparisons](../evidence/choke-check.json), [cycle meter](../signal/carrier_meter.py), [bridge budget](../signal/bridge_budget.py), [mode currents](../../simulation/return-mode-current.json), [carrier list](../../../component-selection/current-build/return-bridge-sample-parts.json) and [China rule](../../../../brain/records/DEC-023-china-sourcing.md). Compare [seven 10 µH parts](parts.json) and [lower values](lower.json) against [China listings](evidence/catalog.json).

## Process
[Inventory](inventory.py) verifies the saved inputs and the KiCad library pad geometry. [Loss](loss.py) checks the 10 µH waveforms and computes separate resistance and current step ratios for lower inductance. Run `python3 -B review.py` in this folder to replace the local calculation. Run `python3 -B review.py --check` to verify it offline. Keep the reading copy editable.

## Outputs
Read [the report](index.html) with [the calculation](evidence/comparison.json). Retain 7443251000 for a new 10 µH simulation. Treat the lower values as exploratory. Keep the working parts list and carrier unchanged. The original U6 allowance still fails this comparison.

## Human check
Trace the bootstrap pins on both TI drawings. Compare one upper resistance and one current limit with the arithmetic. Verify the actual carrier drawing, seller terms for Shanghai and measured inductance at operating bias before a part decision. No powered test or purchase is authorized here.
