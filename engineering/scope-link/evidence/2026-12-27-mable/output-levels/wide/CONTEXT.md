# Loaded output at 1 V/div

## Inputs
Use the [confirmed hookup](../CONTEXT.md), the [idle state](idle.png) and [drive plan](schedule.csv). The lower voltage range was changed with both generator outputs off.

## Process
Use 250 µs/div for rising and returning levels. Repeat the reference and highest setting at 500 µs/div. Restore 250 µs/div with both outputs off. Use only same-screen columns for the voltage across the load.

## Outputs
See the [log](levels.log), [independent readback](independent.jsonl), [restored screen](off.png) and [top step](08-1.png).

## Human check
Inspect step 08 and step 16 at different time bases. Compare the first 200 mVpp reading with the two returns at 500 µs/div. Review pickup in the idle groups.
