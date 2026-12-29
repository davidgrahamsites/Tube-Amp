# T05-G package receipts

## Inputs
Read the frozen control study, archived mainland listings, stock KiCad 10 library and T05-F resistor lands through [the package module](../CONTEXT.md).

## Process
Run ../verify.py with KiCad Python. The package study owns all three receipts. Replace these files in place with --write. Check them in memory with --check. No store request or board write occurs.

## Outputs
[pads.csv](pads.csv) maps each original study pin to its named net and physical pad. [lands.json](lands.json) gives the source digests and top-view library pad centers, drill diameters and copper extents in millimeters. [mainland.csv](mainland.csv) groups exact ordering codes and dates by manufacturer number. Quantity counts cover this module only.

## Human check
Count both output pads for U10. Check K3 and K4 against the same three-piece mainland receipt. Do not count its repeated listing twice. Keep stock, board acceptance and purchase decisions separate.
