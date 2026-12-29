# T05-G board reader

The drawing reader displays a selected part or electrical net. It cannot change any design files.

## Inputs
Read the held [board](../board/T05_Return.kicad_pcb), [geometry](../evidence/geometry.json) and [seal](../evidence/seal.json).

## Process
Run export_map.py with KiCad Python. Read the five filled outlines directly. Link the verified pads, routes and via drills to each named net. Use board coordinates in millimeters. The rear view mirrors the board horizontally.

## Outputs
Use [the board reader](../index.html#board). The generated copper file stays in its evidence folder.

## Human check
Find J3. Select LO_P and then LO_N. Confirm each winding connection reaches a different inductor. Check the two ground planes. Switch to the back. Confirm the position of J3 moves to the left.
