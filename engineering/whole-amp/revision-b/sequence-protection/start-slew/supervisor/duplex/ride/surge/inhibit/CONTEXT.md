# Independent AC trip

## Inputs
The T06 supervisor reviewer owns this desk check. Read the [split-load results](../evidence/result.json). Retain the mechanical interlocks, the upstream supply hold and both fuse groups.

## Process
[guard.py](guard.py) owns line-phase timing, pulse limits and injected faults. [replay.py](replay.py) checks the running window, reset, loss and voltage stress. Run with Python 3 and NumPy from this folder. A replay takes seconds.

    python3 -B replay.py --check

Use --save only to replace the calculated result.

## Outputs
Read the [review](index.html) with the [data](evidence/limits.json). The added barriers have no approved implementation.

## Human check
Compare a 500 µs gap to a 700 µs gap. Recheck the 220 V T1 limit with 500 µs of current interruption delay. Verify both blind and stuck-channel controls. Hold hardware pending a complete isolated source and interruption study.
