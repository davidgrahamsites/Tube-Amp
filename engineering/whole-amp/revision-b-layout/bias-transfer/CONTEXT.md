# Charging current at the bias reference

The board reviewer owns transfer resistance between the power and bias paths. FB-460.

## Inputs
Use the combined, film and direct Power drawings. Read the [current model](../current/CONTEXT.md), including the finish assumptions. Sense R503 pin 2 against R440 pin 2.

## Process
Run bias_plane.py under the pinned LoopViz environment. Compare two mesh sizes with the same ports. Stop each solve at the existing residual limit. Use --check to verify a receipt. Use --rebuild for a new solve. The launcher locks each grid separately. The solver in solve_plane.py checks energy and current. Run python3 -B compare.py to apply the 19 signed center-tap profiles to the six meshes. Use --check to compare with the frozen summary. Leave the signed boards unchanged.

## Outputs
The [evidence](evidence/CONTEXT.md) records board hashes, current balance, voltage transfer and energy error.

## Human check
Trace J1107 pin 1 to C29 pin 2. Compare the positions of R503 and R440. Distinguish the reference shift from output hum.

Run capacitors.py under the same environment for the wider-feed board. Include the C27 and C440 pads separately. Use --check for the independent readback. Read the [review](../../../circuit-workflow/six-checks.html#ground) before comparing cathode references.
