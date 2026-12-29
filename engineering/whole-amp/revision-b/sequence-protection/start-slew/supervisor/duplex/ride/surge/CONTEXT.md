# FB-512 AC input surge

## Owner and scope
The supervisor reviewer owns this desk study. It changes no released wiring, board, order or interlock. The task covers one input pulse, a quick return and fault limits. Plan for a local numerical replay of about one minute.

## Inputs
Use the [DC planning allowance](../evidence/power.json), the [inlet fuse screen](../../../../../../../simulation/inlet-fuse-screen.json), the T1 make and winding fault records and the [existing contactor proof](../../../../../../../tools/check_primary_start_proof.py). The factory waveform is retained as numeric evidence only.

## Process
[trace.py](trace.py) reads the published factory report in memory only if invoked. The normal replay is offline. [rectifier.py](rectifier.py) owns the LRS input sensitivity, [magnet.py](magnet.py) models T2 excitation and [gate.py](gate.py) exercises the permission timing. [split.py](split.py) screens separate current paths, repeated events and thermal controls. [check.py](check.py) checks inputs and compares the saved result.

Run from this folder with Python 3 and NumPy 2.

    python3 -B check.py --check

Use --save only to replace the calculation receipt intentionally. Optional source audit with requests, PyMuPDF, Pillow and network access:

    python3 -B trace.py

## Outputs
Read the [review](index.html) with the [results](evidence/result.json). Manufacturer sources and provisional values are identified in the review. Keep the conditional topology separate from the original selector and contactor files.

## Human check
Check the separate and shared currents at both voltages. Compare a single return with the second pulse. Check the hot short that leaves the auxiliary fuse intact. Require measured waveforms, protected wiring, approved switching and thermal clearance before release.
