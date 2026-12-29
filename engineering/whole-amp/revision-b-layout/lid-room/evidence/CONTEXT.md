# Main access evidence

The review owner preserves the numeric evidence for each stage.

## Inputs
Use [the Main work instructions](../CONTEXT.md) and [the original source receipt](../../board-set/evidence/project.json).

## Process
Check the starting hashes, net assignments and rule results. Keep each failed trial separate. Use the quiet trial as the geometry reference for the replay.

## Outputs
Read project.json, main-audit.json, main-geometry.json and stack.json together. Each changed path uses the Main board hash from project.json.

## Human check
Compare plate.json with quiet.json. Confirm that the GRID_A_FEED path moved while the 5.5000 mm rule stayed in force. Do not use a clean check to approve hardware.
