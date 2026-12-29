# Preamp startup heat

The power review owner maintains this comparison. Keep it separate from the winding detector and the return board.

## Inputs

Read the [four paired startup records](../program/index.html#start), source identities and the manufacturer references in limits.py. Use the actual startup waveform summary from each matching circuit.

## Process

Run `python3 -B review.py` here. Use review.py for identity and file checks. Use limits.py for arithmetic. Run `python3 -B review.py --check` for a readback. The scripts use no circuit solver. Keep the pass, cutoff and regulator conditions separate.

## Outputs

Read the [heat comparison](index.html) and [computed data](evidence/CONTEXT.md). No change to the board, part list, release or power status follows.

## Human check

Find the 7 s observation interval after the 2 ms command. Recompute average power from the first transistor’s integral. Check the separate 75 °C and 25 °C curve assumptions. Confirm that the failed abrupt record has no thermal rating.
