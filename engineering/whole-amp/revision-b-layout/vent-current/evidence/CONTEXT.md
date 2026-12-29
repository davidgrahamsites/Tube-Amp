# Centered Main current evidence
Owner is the centered Main current model. Keep this record separate from ../wider.

## Inputs
Use the 90d03d25 board, the corresponding native geometry and the B1 current controls. Require the board, solver revision and input hashes stored in copper.json.

## Process
The ../factory/vent_* scripts compare 88 net signatures. They rebuild seven small paths and one full ground response. Only an equal nominal current split is folded into the four primary B_PRE inputs. The independent split check verifies the optional DR_P3 reduction.

## Outputs
Use thermal-inputs.json as the index. Its products dictionary maps filenames to SHA-256. main-ports contains the seven assigned multiport bases. main-foil contains the individual paths. main-plane contains the complete GND map. physical-ports adds seven alternative bases. ground-run.json records memory, timing and exit status. split-check.json gives the DR_P3 projection. Keep all source boards outside this folder.

## Human check
Match the six heat files by hash. Check that R146.1 is the fifth physical B_PRE sink. Ensure that R21.1 and R146.1 together receive the first heat input. Confirm DR_P3 is counted once.
