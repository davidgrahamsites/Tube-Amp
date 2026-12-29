# Electrical revision B results

Owner: Whole amplifier integration. Preserve reproducible results and their limits.

## Inputs
Use revision B calculators and their identified sources. Keep measured and simulated values separate.

## Process
Regenerate one current result for each check. Do not edit earlier review results.

## Outputs
The baseline identifies protected files by digest. Numerical records keep inputs, checks, results and known omissions.

## Human check
Compare the 24 board hashes to the saved design before using any report.

The page [worksheet](worksheet.json), [Mac check](worksheet-mac.json) and [earth audit](earth.json) keep their own test results. Check original CAD hashes separately. Run the [signal](../signal/CONTEXT.md) and [supply](../power/CONTEXT.md) studies with the original models.

Read [tank currents](tank.json), [wet gain](wet-verified.json), [fault discrimination](pedal.json) and [selector timing](selector.json) with the [spring report](../spring.html).

See [sheets](sheets/CONTEXT.md) for the inspected drawings. The Reverb records distinguish the archived circuit, B schematic, package readback, JR6 change and full-sheet inspections.

## Drawing and control records

Use power-schematic.json, power-packages.json and power-audit.json for PowerControl. Use drawing-changes.json for the comparison against the three frozen boards. Use relay-permit.json and pin-capacitance.json for the input timing and regulator trials. Confirm that the three comparisons still match before using the contact register.

T09. Rebuild wire-map.json and the unfilled wire-check.csv with [pinlist.py](../harness/pinlist.py). Rerun [verify.py](../harness/verify.py) for wire-screens.json. Check JR6 from the square pad. Never enter measurements into generated files.

## Component and current screens

Use insulation.json, package-gaps.csv, conductor.json and conductor-ledger.csv with [the rule workflow](../rules/CONTEXT.md). The saved DC and AC limits are numerical studies. Keep all physical releases on hold.

## Earlier T05 inputs

Read [the earlier winding check](../winding-data.html). Use mable-dcr.json to recover both winding losses. Compare mable-conditions.json with both netlist identities before interpreting a 20 kHz value. Keep each 2,400-step result once. Check the 1,000 pF cold upper miss at 166 Ω. Use the owner record for later readings.

## Long tones and opening sequences

Use tone-hold records for uninterrupted tone histories. Match the component and calibration hashes to the 18-cycle trials. Read opening-room and opening-train results with shunt-phase. Check the slow and fast peaks independently of each starting indication. Raw solver traces stay in the private cache.
