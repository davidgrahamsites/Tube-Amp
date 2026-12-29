# T05 common effects path

## Inputs
Owner — SEND interface reviewer. FB-537 uses the [T05 design queue](../../../../plans/renegade-working-prototype/tasks.md#ordered-queue), [DEC-016](../../../../brain/records/DEC-016-buffered-loop-expression-selector.md), [DEC-024](../../../../brain/records/DEC-024-mable-return.md), B1 and B1-T board pad assignments, J4 and T07 records and the [loaded K fit](../playing-level/sample-fit/CONTEXT.md).

## Process
One bounded review checks the route from the channel controls through the K2 audio contacts and J4 to the common return, dry mixer and spring input. Keep the separate carrier control J4 out of the audio path. Run the independent branch checks from this folder with Python 3, assertions on. Stop when the two boards agree on these nodes, the model comparisons are accounted for and the plug decision is documented. Leave circuit models and boards unchanged.

## Outputs
Use [the design review](index.html) and its linked inputs. Keep the model calculations separate from bench results. Scope excludes the installed hardware, reverb calibration, amplifier power approval and purchasing.

## Human check
Follow both channel states from U900 to J4. Confirm R612 stays in circuit in both reverb states. Check the jack contact order and supported spring resistor on the unpowered prototype before any later operating tests.

## Reproduction
Allow one short desktop session. Use the local KiCad ngspice runtime and NumPy already used by the fitted K study. The factory source.py reads the board pads and source records. The compare.py calculation reconstructs 24 saved decks, reads the loaded response and checks both J4 routes. The evidence folder owns the numerical record. Use only the offline model cache. Run these commands here.

~~~sh
/usr/bin/python3 -B source.py
/usr/bin/python3 -B compare.py --check
~~~

Use --save only to refresh the numerical record after a change. Check the displayed values in index.html against the new output. The design comparison does not authorize a connection, part order or change to a board.
