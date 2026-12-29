# Reverb plug clearance

The PCB layout owner maintains the two position changes and the native checks.

## Inputs
Read the [integrated design receipt](../board-set/evidence/project.json). Use Reverb from [the three boards](../boards-review/CONTEXT.md). Use the same KiCad 10.0.6 installation, project libraries and Python with sexpdata as the integration check.

## Process
1. Run `python3 -B verify_entry.py /path/to/kicad-cli --check`. The replay uses a temporary sibling of this folder.
2. Compare every nonfill object with the expected edit. Refuse changes outside the two moves and four short route edits.
3. Check the exact board hash after independent refill. Run ERC, DRC and schematic parity. Include all enabled severities.
4. Use entry.py with a fresh .entry-jr1 sibling and KiCad refill only for an initial issue. Use verify_entry.py with that path instead of --check to issue into an empty destination. Keep the 110-file source intact.

## Outputs
Read [the receipt](evidence/project.json) and [the alternative Reverb project](../plug-review/CONTEXT.md). Keep receipts separate from native files.

## Human check
Confirm JR1 pin order. Check the plug mouth, insertion path and wires at C601 and R612. Confirm the four inherited schematic settings. Keep the hardware on hold.
