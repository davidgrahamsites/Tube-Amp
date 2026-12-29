# Rectifier heat spreading

## Inputs

Start at the [rectifier report](index.html). Use the [checked plug trial](../mating/index.html), [frozen patch](../mating/evidence/j1109.patch), [native checks](../mating/evidence/checks.json) and [four-segment alternative](../mating/evidence/alternative.json).

## Process

The connector owner changes only selected tracks in a disposable copy. Use the [factory](factory/CONTEXT.md) to rebuild the board. The thermal owner compares this geometry with both prior boards. Read [the three-board heat comparison](../plug-heat.html#maps) before making a thermal decision. Keep all three studies separate.

## Outputs

The [evidence folder](evidence/CONTEXT.md) holds this trial's incremental patch, native checks and insulation screen. Leave the active B1 layout, the plug trial and their evidence unchanged.

## Human check

Check the diode midpoint copper on both faces. Check the layer change at J1106.3. Compare peak pad temperatures under the same electrical load before adopting any board.
