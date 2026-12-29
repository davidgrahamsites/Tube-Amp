# Pilot evidence

## Inputs and process
Follow the [parent contract](../CONTEXT.md). The checker reads the independent AC trip limits and uses the same rectifier sensitivity.

## Outputs
[pilot.json](pilot.json) stores the cold-start variants, reset outcomes and electrical limits.

## Human check
Compare the two charging cases. Check the 220 µF failure and the separate 20 µs stop requirement.
