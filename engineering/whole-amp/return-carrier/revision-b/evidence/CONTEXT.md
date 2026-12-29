# T05-B native evidence

The T05-B verifier owns these records.

## Inputs
Use the candidate electrical contract and the unchanged T05-A reference. Check the native pin names, two exported nets, package drawings and board cutouts.

## Process
Run the issued file check in ../seal_b.py. Require zero circuit and layout violations. Match the board net names and all component values. Confirm both output copper paths stay unchanged. Use geometry.json only for shape comparisons. Use drc.json for the full schematic parity result.

## Outputs
Keep the five native SVG sheets and input identity here. The independent native file receipt is seal.json.

## Human check
Inspect the revised R16 clearance to the ground label on sheet 3. Confirm that the original 141 pin assignments remain and four pins were added. Do not treat the board fit as evidence of measured control behavior.
