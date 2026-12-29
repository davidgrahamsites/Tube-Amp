# T05-B KiCad design

The return carrier designer owns this development board. Keep this assembly separate from T05-A. It is an alternate electrical circuit.

## Inputs
Use [the T05-B contract](../CONTEXT.md), [the verified pin table](../evidence/intent.json) and [the placement adapter](../../placement-b/CONTEXT.md).

## Process
Open T05_Return.kicad_pro in KiCad 10. Check the project-local DAP and film footprints. Keep the 70 µm outer copper and the two thin inner layers. Use the symbol fields as trial identifications only.

## Outputs
The board and five sheets are editable. Keep the files off the production route. These files carry no assembly, connection, purchasing or power authorization.

## Human check
Verify T05-B on the board and each title block. Find R15 and R16. Check the 5.10 kΩ R4 value. Compare U2 output pins 23 and 21 with the two independent J3 contacts.
