# Wide Main current evidence
Owner is the wide-relief Main current model. Keep the centered files in ../evidence unchanged.

## Inputs
Use the 8971c4f5 board, the corresponding native geometry and the full centered manifest. Check both hashes against thermal-inputs.json.

## Process
The ../factory/wide_* scripts compare 88 signatures. They solve the seven new small networks and a separate full ground return. They retain the centered B_PRE fold and refresh both COIL_CH relay paths. The split check confirms both candidates have the same DR_P3 response.

## Outputs
Use thermal-inputs.json as the index. Its products dictionary maps filenames to SHA-256. main-ports contains the seven primary multiport bases. main-foil contains the individual paths. main-plane contains the full GND map. physical-ports includes all twelve changed small networks since B1. ground-run.json records memory, timing and exit status. split-check.json gives the DR_P3 reduction.

## Human check
Check eight changed nets since the centered board and thirteen since B1. Match both relay inputs to K1.16 and K2.16. Keep D331.2 and D332.2 outside the ordinary steady coil assignment. Check the full vent relief around C14.1 against copper.json.
