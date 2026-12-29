# T05-G stability results
Owner: return filter reviewer. Keep one numerical receipt for the [study](../index.html).

## Inputs
Use the source hashes, model identity and cases in the receipt.

## Process
Reproduce the cases with [run_review.py](../run_review.py) and [controls.py](../controls.py) with --check. Use --save after reviewing any intended input change. Keep vendor model text out of this folder.

## Outputs
Read [results.json](results.json) for every sweep and step. Read [controls.json](controls.json) for idle, alternative and tolerance results. Raw solver vectors stay in memory.

## Human check
Compare the minimum phase margin and longest settling time with the report. Confirm which follower and test conditions produced each.
