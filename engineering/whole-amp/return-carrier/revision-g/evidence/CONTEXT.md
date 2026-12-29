# T05-G drawing evidence

The return board designer owns the receipts. The scripts one level up own calculations.

## Inputs
Use the [native project](../board/T05_Return.kicad_pro) and [drawing sources](../CONTEXT.md).

## Process
Use [seal_g.py](../seal_g.py) to compare the 30 drawing files and their provenance. Use the replay option to rerun native checks in a temporary folder. Keep routing experiments outside this folder.

## Outputs
Read [pin identity](electrical.json), [placement and copper](geometry.json), [plot checks](apertures.json), [ERC](erc.json), [DRC](drc.json) and the [hashes](seal.json). Values in fit.json and fine.json use millimeters in component view with a top left origin.

## Human check
Count 793 electrical pin functions and 798 numbered copper lands. Find the second land on U10 pin 2. Find both rectangles on U5 pins 1, 4, 7 and 10. Confirm 12 deliberate open pins. Retain every bench hold.
