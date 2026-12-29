# Saved rule checks

## Inputs
Use the [read-only comparison](../CONTEXT.md) with the current KiCad CLI.

## Process
Match the original board and rules, the generated rules and the result of each isolated check. Keep failed cases.

## Outputs
Save one JSON file for each of the three boards. Do not store the temporary native projects.

## Human check
Read the reported net pair, rule name and location. Reopen the same spot on the named copper layer.
