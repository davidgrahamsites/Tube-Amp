# B1 conductor constraints

Owner: Electrical integration.

## Inputs
Use the Revision B insulation and conductor ledgers. Add only the new physical contact names and stack assumptions.

## Process
Keep separate ranges for air and surface paths. Use dimensions in mm and current in A. Apply the higher source limit to a pair. Check against the selected drawing and soldered part.

## Outputs
Supply the placement solver, copper solver, native rule set and independent inspection with named constraints.

## Human check
Compare the worst plate, red secondary, bulk, bias and dry paths. Check that no open pin or chassis screw bypasses its barrier.
