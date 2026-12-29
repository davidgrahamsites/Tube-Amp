# Reserve-stage records

## Inputs

Read each case dictionary with ../reserve.py. Time starts at the through fault 100 µs into the transient. The four arming tests use a disconnected fault path.

## Process

Join lane-0.json and lane-1.json by index. The gate and port cutoff fields use the last sample above or equal to 100 µA in absolute value and report the next sample. The reported delay subtracts the fault time. A missing marker requires inspection. The corresponding currents, voltages and latch states remain visible.

## Outputs

The two JSON files hold scalar readings and deck hashes. state-0.json and state-1.json give each voltage as first sample, minimum and maximum across the complete run. These checks repeat the same 40 cases. summary.json checks counts, time-step refinement, timing and power limits. SHA-256 hashes use paths relative to breaker/.

## Human check

Trace the overvoltage control from ov_us to absolute port opening at port_us plus 100 µs. Check that the three-shorts control still carries current. Compare the high-leakage results with the base and reverse-current cases.
