# T06 leakage and screen choke

Use the [independent shutdown update](guard/CONTEXT.md) for the next model. Preserve this study as the FB-501 comparison.

The T06 supply reviewer owns the leakage and choke study. The [engineering decision](index.html) updates the trial only. The storage owner retains the original FB-496 fixtures.

## Inputs

Read the [earlier feed](../CONTEXT.md), [reserve cutoff](../reserve/CONTEXT.md), [paired supervision](../../supervisor/duplex/CONTEXT.md) and [screen supply](../../../../screen.html) first. Use the same Python, ngspice library and private US1M model as the earlier feed replay. The project owner requested better insulation and low winding loss for existing chokes.

## Process

1. [feed.py](feed.py) adds the blocking diodes, local return and clamp. [gate.py](gate.py) changes only the two added gate resistances.
2. [solve.py](solve.py) measures current through the 646 Ω feed. [limits501.py](limits501.py) owns the independent DC, charge and power checks.
3. [study.py](study.py) compares the three returns. [matrix501.py](matrix501.py) tests individual faults. [slow.py](slow.py) and [low.py](low.py) test lost sensing and the lower current threshold.
4. [replay501.py](replay501.py) retains the earlier cases. [final501.py](final501.py) tests 330 Ω gates. [replay_checked.py](replay_checked.py) records solver retries. Retry only incomplete time spans, invalid initial states, or numerical checks. Never retry to replace a circuit failure.
5. [startup501.py](startup501.py) attaches the revised path to the existing 14 s full supply. Both cold-start sets include the screen choke. Use one paired comparison at each mains endpoint.
6. [check501.py](check501.py) checks the circuit identities, inputs, currents, charge, time windows, rejected cases and results. Run this checker for routine review. Use the parent run environment.

## Outputs

Keep compact [run evidence](evidence/CONTEXT.md) separate from source code. Record the L1 decision in the [component register](../../../../../../component-selection/coverage.json) and the [project handoff](../../../../../../../Renegade_Codex_Handoff.md). Leave the sealed boards in place.

## Human check

Read the 84 matched feed results first. Compare the separate failures with both controls blind. Check the measured hot leakage, blocked reverse current, pickup delays and fitted choke data before release. Verify the actual L1 pulse capability and insulation. The screen current excludes EL34 plate current.
