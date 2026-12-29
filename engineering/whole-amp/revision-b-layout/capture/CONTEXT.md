# Build the B1 board interface

Owner: Circuit integration.

## Inputs
Use the checked Revision B drawing receipts, one-unit harness contacts, local component libraries and source part numbers.

## Process
Read each symbol and sheet by ID. Move only the board connection to a grouped header. Retain circuit references to the external parts. Generate the new schematic sheets, symbol paths, footprints and netlist. Stop on a missing contact or library.

## Outputs
Write B1 design files under cad and comparison records under evidence. Keep the dated B sources intact.

## Human check
Trace a V1 plate and one pedal contact from the old schematic to its new contact. Check each chip pin 1 and exposed pad from the data sheet.
