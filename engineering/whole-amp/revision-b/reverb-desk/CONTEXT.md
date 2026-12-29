# T07 reverb interface review

Luna owns the B1 command and spring branch comparison for the electric prototype. The existing board, selector and tank records keep their original owners.

## Inputs
Read the [T07 row](../../../../plans/renegade-working-prototype/tasks.md), [FB-242 decision](../../../../brain/records/DEC-016-buffered-loop-expression-selector.md), [registered Reverb project](../../revision-b-layout/reverb-entry/evidence/project.json), the [B1 spring study](../spring.html) and [R605 support record](../../../component-selection/current-build/r605-offer.json).

## Process
Use Python 3 with NumPy, assertions enabled and the local KiCad command line. Run <code>python3 -B run.py --check</code> here. The adapter copies 20 registered files to a temporary directory, exports a new XML netlist, reads the saved PCB and removes its temporary files. The command checks use the existing behavioral model. The spring check uses a separate impedance calculation. Use --record only for a reviewed change.

## Outputs
The [reader](index.html) interprets the [numeric receipt](evidence/CONTEXT.md). No native project, firmware, parts register or signed test changes here.

## Human check
Compare JR7 pins 3 and 4 with the two analog switch inputs. Trace both ends of the R605 branch. Check which physical support the single series resistor would use. Keep spring drive, controller, mounting, fabrication and operation on hold.
