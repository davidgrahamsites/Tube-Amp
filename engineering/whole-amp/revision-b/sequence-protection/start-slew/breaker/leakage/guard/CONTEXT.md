# T06 fault isolation

Read the [later current response trial](balance/CONTEXT.md) for the open 300 V case. Preserve this baseline.

## Inputs

The supply reviewer owns this trial. Use the [145 retained cases](../final501.py), [solver](../solve.py), [startup](../startup501.py), [duplex control](../../../supervisor/duplex/CONTEXT.md) and existing control loss fixtures. Keep the previous revision intact.

## Process

Allow several minutes for an automatic ngspice run. Test the original fault stimuli first. Check both normal mains selections and adverse controls. The control reviewers own the separate fast loss path and the third interlock. The supply reviewer checks how they stop the feed. Keep changed data separate from the prior evidence.

## Outputs

Use the local HTML report and checked evidence for the next design decision. Record separate simulation, logic and physical status.

## Human check

Compare the new cutoff with the six failed indices. Check the installed leakage, pulse loading, trip levels, independence and actual timing before release. Keep sealed boards unchanged.

## Reproduce the checks

Use Python 3.13 and the [parent simulator environment](../CONTEXT.md). Run `python3 -B verify.py` here. It reconstructs the short-run circuits and checks the archived results and the charge budget. Keep the earlier 145 fixtures intact. The [batch adapter](batches.py) maps each sequence to its solver and evidence file. Run `python3 -B batches.py combined 0` to replay the first of four lanes. Repeat for 1, 2 and 3. Other sequence counts are in GROUPS. During an intentional update review changes before using --save, then refresh the summary last.

- [Circuit adapter](circuit.py) and [test definitions](testfeed.py) retain the original feed and criteria. The six failures occupy indices 87, 101, 118, 119, 122 and 123.
- [Load transfers](extra.py), [RUN threshold](steady.py), [sensitivity limits](limits.py) and [combined range](run_range.py) specify the successive design trials. [Guard link](guard_link.py) supplies a separate loss signal. [Overlap](overlap.py) tests nearby loads.
- [Cold starts](cold.py) use the line, winding resistance and config from the receipt. Pass the config as JSON in the third argument. [Range transfers](transfer.py) take line, resistance and the numerical method index. Stop at 14 s. The solver settings change iteration count, integration step or tolerances. Keep the electrical limits unchanged. Recheck both the charging phase and the latch after the transfer.
- [Warm load](warm.py) bounds current from prior loaded runs. Do not count the arithmetic as a powered test.
