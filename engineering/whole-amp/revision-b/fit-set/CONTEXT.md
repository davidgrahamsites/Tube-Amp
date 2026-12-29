# T05-B filter checks across the winding options

The return design owner maintains this comparison. Never change the owner's test configuration.

## Inputs
Read [the revised resistor selection](../return-duration/index.html), [switching comparison](../driven.html), [older timing table](../signal/leg_fit.py) and [B current calculation](../../return-carrier/revision-b/analysis/CONTEXT.md). Use the model cache and one numerical thread.

## Process
Use fit_model.py to generate a cold calibration and the later working circuit. Use the revised 784.0 pF target at 1,000 pF and 0.7 Ω. Retain the previous fitted targets at the other eight combinations. Keep all parts, wiring, temperature assumptions and trim unchanged for a given specimen while changing stimulus frequency. Run run_set.py with the model cache and 1:54:-1 for the selection tone. Use 1:54:0 for the other two tones. Verify each group with --check. Do not promote the selector estimates to switched driver results.

## Outputs
Store individual test inputs and measurements in the cache. Keep the [review](evidence/CONTEXT.md) separate from the model source and from earlier results.

## Human check
Find one high and one low case. Check that each uses the same filter and trim at all three frequencies. Verify the 1,000 pF, 0.7 Ω cases agree with the earlier short run.

## Full replay

Use read_fit.py for each saved run. Use pin_contract.py for the two boards. Use allowance.py for the different protection loads. Run compare_set.py CACHE --selection for the first 54 cases. Omit --selection for the full 162. Run grade_view.py for the complete dataset. Repeat each with --check. Test [the three-tone reader](../revised-filter.html) with node test_replay.cjs in the offline reader environment. Compare every allowance at both widths. Read the [switched waveform check](../../return-carrier/timing.html#pulses) separately.
