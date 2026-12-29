# Route planning

Owner: Copper layout.

## Inputs
Use current footprint geometry, connectivity, layer assignments, supply widths and the insulation matrix.

## Process
Connect one branch at a time. Keep clearance to supports, milled slots and the outer edge. Send all misses to the operator. Keep KiCad and the independent current checks separate.

## Outputs
Write scratch route trials. Retain the selected tracks and via coordinates with the board.

## Human check
Trace one loop from source to load and back. Inspect small lands, every via, plane cuts, DRC findings and circuit identity.
