# Channel-transfer mute trial

Owner: effects-loop and switching integration.

Inputs: CB-133 two-channel selector, TI OPAx134 model, Omron G5V-2-H1 DC12 relay, Panasonic AQY412EH optical shunts and the proposed LM339 control.

Process: Run screen.py in this directory with Python, NumPy and the project ngspice runtime. It simulates the coil/LED control, assigns contact times to coil-current crossings, then applies both contact and shunt conductances to the powered audio circuit. Ideal supply rails decouple the two solves. Apply rail-loss cases to the controller separately.

Outputs: ../../review/selector-transfer-mute.json contains the sampled voltage, current, timing and numerical controls. The active schematic and board own adopted circuits.

Human check: On the prototype compare both LED currents and the two K2 poles with the send signal during a channel change. A playing-note listening check follows the electrical test.

Run sequencing.py for startup and delayed reset, permission.py for the reset-output load sweep, and loading.py for attenuation and buffer fault current. See ../../layout.html#cb149 for the shunt model, optical and contact timing assumptions. The low-voltage gate uses a 1.8 kΩ base pull-down.
