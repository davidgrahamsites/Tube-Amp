# Removable connections

Owner: Amplifier integration. Define the wire interfaces and checks. Keep drawing pins distinct from new plug proposals.

## Inputs
Read the three checked study package files, the frozen land list, the nine Main controls and the manufacturer limits. The 600R-1 table describes the former circuit.

## Process
Run `python3 -B pinlist.py` and `python3 -B verify.py` here. Read the contact numbers in both directions. Run `python3 -B report.py` after verification. Never drive real equipment.

## Outputs
Write the [wire map](../evidence/wire-map.json), [blank continuity record](../evidence/wire-check.csv) and [reader](../harness.html). Keep only the definitions and checks here.

## Human check
Compare the JC021 charge and load leads. Check JM031 and JM044 have no wires. Verify JR6 from the square pad. Check every detachable pair for wrong insertion.
