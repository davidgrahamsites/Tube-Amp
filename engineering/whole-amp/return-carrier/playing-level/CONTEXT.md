# Loaded T05-K playing level

FB-522. Use the [Mable sample check](sample-fit/CONTEXT.md) and [gain resistor review](resistor-check/CONTEXT.md). Keep the historical winding assumptions and old resistor options as controls. The [owner selected the Mable](../../../../brain/records/DEC-024-mable-return.md). No change to hardware status follows.

**FB-470.** Follow [the transformer and switching checks](recovery/CONTEXT.md) after reproducing the early stops. Keep the historical attempts intact.

## Inputs

The return circuit reviewer owns the comparison from J4 through JR1 and the spring send.
Read [T05](../../../../plans/renegade-working-prototype/tasks.md#ordered-queue), the
[comparison limit](../../simulation/return-swing-review.html#return-musical-band-decision),
[B1](../../revision-b-layout/cad/CONTEXT.md), [K](../revision-k/CONTEXT.md) and
[the K fixture](../feedback-response/CONTEXT.md). Use the read-only local model folder
named in bench.py. Keep all prior boards, source models and measurements intact.

## Process

Check the loaded gain, the 5, 10 and 20 kHz response and the strong 20 kHz window.
Compare adjustments only if they can change the choice of timing capacitors. Stop
before choosing fitted parts without measured winding and board data. Budget one
CPU lane for a replay. The complete transient replay takes several minutes.

Run here with the system Python. Keep assertions on. Use the same interpreter
that produced the K circuit hashes. Python 3.13 can format the area estimates
differently. Run the PA340 control separately to isolate its older imports.

```sh
/usr/bin/python3 -B verify.py --check
/usr/bin/python3 -B plot.py --check
```

For a fresh simulation, run the following lines in order. Switching.py records
the two incomplete simulations and their stopping times. A matching stop verifies
the receipt only. Any later complete result needs a new decision.

```sh
/usr/bin/python3 -B original.py --check
/usr/bin/python3 -B compare.py --check
/usr/bin/python3 -B direct.py --check
/usr/bin/python3 -B strong.py --check
/usr/bin/python3 -B refit.py --check
/usr/bin/python3 -B adjust.py --check
/usr/bin/python3 -B margin.py --check
/usr/bin/python3 -B switching.py heavier 783 10 --check
/usr/bin/python3 -B switching.py heavier 781 10 --check
/usr/bin/python3 -B differential.py --check
/usr/bin/python3 -B verify.py --check
/usr/bin/python3 -B plot.py --check
```

## Outputs

Read [the report](index.html). Use [the evidence contract](evidence/CONTEXT.md) to
locate each record. The study compares circuits. It does not modify or approve one.

## Human check

Trace the 38.2 kΩ B1 feedback leg and the ground leg on Main. Compare the two
1 nF winding examples at the same wiper setting before and after drift. Check
the 20 kHz lower edge under both forms of drive. Keep the estimated voltage
separate from a complete switched simulation. Require measured winding response,
mute closure times, installed timing and recovery for hardware acceptance at T18.
Use the [signed prebuild design](../design-review/index.html) for T05.


## Isolated receiver replay

Use `split_probe.py` to send just the 780 pF pulse cards into the downstream circuit.
Keep both sources and the 10 ns maximum step. Run each case in a separate process.

```sh
/usr/bin/python3 -B split_probe.py heavier --check
/usr/bin/python3 -B split_probe.py lighter --check
```

Compare the [receiver receipts](evidence/split/CONTEXT.md) with the two earlier full
trials. Keep solver diagnostics separate from complete results.

FB-487. Follow the [return margin study](reserve/index.html) and [winding sensitivity](reserve/winding/index.html) after the recovered pulses. Apply the 10 ppm/°C grade to R909 through R911. Keep the original 25 ppm/°C codes on hold.
