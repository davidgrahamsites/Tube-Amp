# Chassis, harness and return interfaces

Owner: Amplifier integration. Own the electrical crossing between assemblies.

## Inputs
Read the [ground contract](../../reverb-600/grounding-contract.json) and [jack interface](../../three-board-layout/panel-jack-harness.json). Use the frozen board interfaces as evidence only.

## Process
Run earth.py. Export historical netlists into temporary storage. Check the proposed assembly graph separately. Keep the protective path independent of the signal bond.

## Outputs
Use the [logical audit](../evidence/earth.json). Record circuit contacts, keying and return paths before any future routing.

## Human check
Match the named metal parts against the physical assembly. Account for every extra contact, insulating washer and detachable panel. Keep the safety stud dedicated.

Use read-mute.js only to connect [mute.html](../mute.html) to the signed voltage columns in [mute.csv](mute.csv) and the separate mute-record.js calculation. A file stays local. The saved JSON cannot enable a hardware output.
