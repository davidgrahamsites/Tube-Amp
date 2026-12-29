# Main vent current paths
Owner is the Main copper calculation. It provides current maps to the whole-amp heat model. This folder contains no board, thermal grid or release.

## Inputs
Use the Main B1 board and its current records under ../evidence. Compare the centered split-pair board 90d03d25 with the wide-relief board 8971c4f5. Use ../native/vent_build.py and ../native/vent_wide.py for disposable boards. Match the actual full SHA-256 in each manifest.

## Process
Check every net, pad and stack. Reuse an earlier current map only for matching copper, terminal names and grid. Build changed small paths separately from the guarded ground run. Preserve the original four B_PRE inputs. Check the signed contribution of every split terminal against the original matrix. Test the actual heat reader. See [the replay](factory/CONTEXT.md).

## Outputs
Read [the comparison](index.html). Use [the centered manifest](evidence/thermal-inputs.json) or [the wider manifest](wider/thermal-inputs.json) with all six heat files from its own folder. Use physical-ports files for replacement cases only. The split-check receipts cover the optional one-current DR_P3 conversion. The downstream heat module owns loss assignment and all temperatures.

## Human check
Match a board hash to the manifest. Check J1007.2 to R21.1 and R146.1. Keep the sum in one input. Check the same split on J1003.1 to R21.2 and R146.2. Count DR_P3 once. Check the wider COIL_CH path to K2.16. Confirm the heat reader gives zero assigned current to an unexcited probe. Keep power and fabrication on hold.
