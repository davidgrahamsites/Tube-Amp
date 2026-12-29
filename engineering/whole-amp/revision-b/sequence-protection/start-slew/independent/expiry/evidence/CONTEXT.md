# Split-receiver simulation records

## Inputs

Use the exact settings under case in every row. The netlist hash identifies the generated circuit. Read the meter and checker one level up. There are no oscilloscope data.

## Process

Combine even and odd lanes by index. Use zero-based file positions in pilot.json and markers.json. Start a supervisor loss, induced overcurrent or missing-refresh event at 100 µs. Use trip_us for the charged voltage cases. The checker subtracts 100 µs from channel_us for current, empty and missing. These cases do not have a voltage trip. Restart row 57 contains later recharge current. Read challenge row 47 to time the first cutoff.

## Outputs

- pilot.json has five initial delay checks.
- replay-0.json and replay-1.json contain 71 tests of the selected architecture and negative controls.
- challenge-0.json and challenge-1.json contain 53 qualifying, power, recharge and adverse checks.
- markers.json contains eight 25 ns checks. The datum_us field stays null if the rail never reached 297.4 V.
- initial.json compares all 137 requested voltages with the first computed sample on a separate initialization replay. These are checks of the retained netlists. They do not add 137 new transient cases.
- summary.json lists all 137 outcomes and digests. The 31 and 41 timing subsets omit complete defeats, which are reported separately. The terminal-current range uses timely 4.7 kΩ, 5 µs cases.

## Human check

Check each recorded opening against its three measured current contributions. Inspect both the 100 ns and 25 ns DC control. Confirm that a cleared latch cannot shut down the two deliberately stuck inhibits when pulses continue.
