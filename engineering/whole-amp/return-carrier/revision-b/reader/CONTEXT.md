# T05-B board reader

The carrier reviewer owns the offline inspection page. The issued KiCad files and their schematic parity check remain authoritative.

## Inputs

Read [the issue seal](../evidence/seal.json), its 13 native files and ten evidence entries. Use the exact PCB with LoopViz, KiCad 10.0.6 and the T05-B reference map. Keep earlier T05-A electrical and thermal estimates out of the viewer.

## Process

Run `vectors.py /absolute/path/to/kicad-cli` with LoopViz available on the Python import path. Repeat with `--check`. The reader extracts the saved copper, filled zones, vias, pad shapes and each terminal. It plots both silk layers in a temporary folder. Run `node verify.cjs` with the dedicated headless shell and reader dependencies configured. Check desktop and phone views offline.

## Outputs

Read [the T05-B page](../../candidate.html). Keep display logic, styling and the [generated geometry](evidence/CONTEXT.md) separate. The viewer provides trace geometry and net membership. The electrical and heat checks have independent owners.

## Human check

Find R15 at U2 pin 12 and R16 at pin 1. Switch to the second pin of either resistor. Check the two adjacent ground vias on the inner 15 V layer. Follow L1 to J3 pin 1 and L2 to J3 pin 2. Verify the open SYNC pin. Keep the carrier disconnected.
