# T05-B viewer evidence

The carrier reviewer owns these generated files.

## Inputs

Use only the signed T05-B board and the approved native plots from the parent revision. The [extractor](../vectors.py) checks the issue hashes before and after reading.

## Process

Generate copper.js with the extractor. Compare the output using its check mode. Run the offline headless tests from the parent folder. Replace generated evidence only after checks pass.

## Outputs

Use [the geometry](copper.js) for the interactive board. Read the [headless test result](reader.json) for the checked routes, widths and source hashes. The schematic, native PCB and issue records live in the parent revision.

## Human check

Compare the six revised resistors against the issued drawing. Confirm both board surfaces say T05-B. Select pin 16 on U2. It must have no linked route.
