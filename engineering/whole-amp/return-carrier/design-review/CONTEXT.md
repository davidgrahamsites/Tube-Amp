# T05 effects loop design review

## Ownership and scope
FB-537. Integration owns the electric send and return design at the T05 boundary. One desk review. Use the [task queue](../../../../plans/renegade-working-prototype/tasks.md#ordered-queue) and FB-536. No board edit, hardware command or release.

## Inputs
Use the selected Mable sample, the B1-T drawings and K driver sheets. Read the recorded playing and overload cases, connector nets, fit ranges, mute tests and supply limits. The separate send and rating reviews own their calculations. Keep the original boards and unsuccessful trials.

## Process
Trace every signal crossing. Check placement of the loop, damping, calibration, loaded response, shutdown, protection and recovery at their named conditions. Check part and supply limits. Evaluate the designs and their boundaries independently of purchasing and physical acceptance. Store results in evidence. Use the system Python with assertions enabled.

## Outputs
Publish the design sheet and inspection record in index.html. Retain paths and source identities with the checks. Keep T06 for supply integration and T13 through T16 for final capture, layout and release.

## Human check
Trace the signal from the send to both channels of the return, through the floating winding pair and back to the mixer. Check the two mute paths on the same event. Review the holds before any physical work. Record results only on built hardware under T17 and T18.

## Reproduce FB-537
Run from this folder with the system Python. KiCad CLI 10.0.6 reads the four original projects. The terminal check compares selected pins and values only. It does not replace final native review. The input models and CPU limits are in [the sample study](../playing-level/sample-fit/CONTEXT.md).

~~~sh
/usr/bin/python3 -B pins.py --check
/usr/bin/python3 -B guard.py --check
/usr/bin/python3 -B verify.py --check
/usr/bin/python3 -B integrate.py --check
~~~

Run transition.py --check for the two 15 ms histories. Run stress.py --check for the four 18-cycle checks. Use the same interpreter and one solver lane. Each program accepts --save to replace only its own evidence. Run verify and integrate last. Review [the signal and command drawings](index.html) together with the exact pin schedule. The open T06 failure is intentional in the evidence. Recheck it when the supply protection changes.
