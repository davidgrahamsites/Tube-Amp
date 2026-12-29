# T05-C field and circuit results

The return design owner maintains the evidence for [this study](../CONTEXT.md).

## Inputs
Use the sealed board, the 54-circuit grade set and the earlier low and high averaged holds. Keep their source hashes.

## Process
Read fields.json for capacitance and centers.json for the 20 kHz estimate. Read initial.json for the original failed cases and the first short fixed pair. Use capacitors.json for the 28 China records. Generate viewer.js only from verified files. Leave the current source and model cache separate.

## Outputs
Keep one current result per distinct comparison. Preserve the rejected raw cases and the control assumptions. No file authorizes fabrication, purchase or power.

## Human check
Compare the field source hash to the board. Check that a 47 pF C9 appears as an example. Confirm every test uses the correct reference, frequency, stop cycle and physical bank setting.
