# Drawing verification and generation

Owner: Electrical integration. Read and verify native schematic data independently of the board editor.

## Inputs
Read the [review](../../design-review/index.html), preserved 600R-1 hierarchy, the Main and PowerControl drawings and three frozen board drafts. Use KiCad 10.0.6.

## Process
Run `python3 -B engineering/whole-amp/revision-b/drawings/sources.py "$T/cad-read"` from the workspace root. Set T to an external temporary directory. The reader exports XML and verifies net, sheet and component counts. Read copper pads with the independent project adapter. Check all input hashes again.

## Outputs
Keep the inspection data in scratch. Keep development drawings separate from original CAD. Place the comparison and visual assessments under [evidence](../evidence/CONTEXT.md).

## Human check
Look up both ends of R31. Check the fixed 4 Ω tap against the output selector drawing and its terminal record. Stop if a board hash changes.

Run `python3 -B engineering/whole-amp/revision-b/drawings/pin_map.py "$T/cad-read"` after the native exports. It reads the original drawing and pad tables. Keep all named and unused pins in [pin-identity.json](../evidence/pin-identity.json). Check U901 against TI revision B.

### Verify the Reverb studies
Run `pin_map.py "$T/cad-read"` after the source export. Set `D=engineering/whole-amp/revision-b/drawings`. Run `python3 -B "$D/issue.py" "$T/cad-read" "$T/sheets" reverb-reference`. Repeat for `reverb`. The default checks current hashes and compares staged, saved and requested terminals. Use `--issue` only for an intended schematic change. It stops on a local edit. Run `python3 -B "$D/package_check.py" "$T/sheets"` and `python3 -B "$D/inspect_sheets.py" "$T/sheets" reverb`. Inspect each page and region before updating the inspection hashes. Use `--reviewed` after the visual check. The files under [cad](../cad/CONTEXT.md) are electrical studies. The JR6 package is unplaced.

## Main B
Use `main_contract.py` for circuit differences. Use `main_parts.py` for packages and `body_trials.py` for the nine unplaced part outlines. Use `main_input.py`, `main_loop.py` and `main_output.py` for functional pages. `main_b.py` assembles the hierarchy. Run `issue.py` with `main` and complete the export before `main_check.py`. Review each vector sheet and enlarged area. Check the audit with `inspect_sheets.py`. Trace JM031 and JM044 to the unbuffered side of R901. Confirm the five open pins. Keep component trials independent of a PCB.

## PowerControl B and three-board comparison

Use pc_base.py, pc_high.py, pc_aux.py and pc_u5.py for connections. Use pc_parts.py for part marks. Keep the drawing code in pc_voltage.py, pc_audio.py, pc_clamp.py and pc_switches.py. Use pc_b.py for the sheet list. Use the power case of issue.py with the same arguments as the Reverb check. Run power_check.py on the completed export folder. It checks power-pins.txt by contact number and generates the 24 heater resistance entries independently. Keep the 19 unused pins explicit. Inspect all 25 sheets and their enlarged areas. Compare the new pin 3 and pin 6 assignments against Table 7-1 of the SN74LVC1G97 data sheet.

After all three package checks, run drawing_changes.py. It verifies the saved drawing files, board hashes, package records and reasons for changed pins. Count both physical holes on each doubled contact. Confirm the old board, the study and the assembly quantities separately. See [power.html](../power.html#three).

## Check the revised parts
Inspect R31 against the 100 kΩ MBB trial. Check the 28 Main body positions. Compare all eight 200 Ω resistors on PowerControl sheet 8 with the separate eight 100 Ω output parts. Check both changes against the revised parts list.

Use [sheet 16](../evidence/sheets/power-16.svg) for U211. The order code is TLV1805DBVR. Check the TI pin table against power_check.py. Inspect both the page and the input and feedback region. On December 25, only sheet 16 changed. All other reviewed renders matched. Retain 504 unchanged net memberships and the complete ERC result in [the audit](../evidence/power-audit.json).

For PowerControl sheet 13, compare pin 2 and the tab with NEG_RAW. Check U7 pin 1 at GND and pin 3 at −15 V. Verify TI LM7915CT/NOPB, capacitor polarity and both protection diodes. Use [the revised limits](../aux.html#rails). Hold the older board and pin records as comparison evidence.

## Current PowerControl B

Keep the U211 count above with the earlier drawing. Read [sheet 03](../evidence/sheets/power-03.svg) and [the inspection](../evidence/power-audit.json). Check 224 components, 516 pin memberships and 134 nets including 19 unused pins. The six extra resistors change only the reservoir sheet. Compare both ends of each string, the six separate inner nodes and the US1M cathodes. Keep PCB layout on hold.
