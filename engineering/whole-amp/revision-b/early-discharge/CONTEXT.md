# C12 discharge after a Power R17 fault

## Owner and scope

Compare passive backup paths between B_PRE and B_EARLY. Keep Power R17 separate from the return carrier R17. This module owns only the calculation, its local evidence and the [readable report](index.html). The [early-feed owner](../../revision-b-layout/early-feed/CONTEXT.md) owns KiCad, clearances and the physical trial. No release, power, service time, ordering or hardware permission comes from this study.

## Inputs

[Power packages](../evidence/power-packages.json) identify C12, C13, C25 and R17. [The pickup model](../../tools/check_residual_monitor.py), [the passive model](../power/passive_tail.py), [the programming study](../sequence-protection/program/discharge.py) and its [96 records](../sequence-protection/program/evidence/tail.json) set the reference. [The archived R17 review](../../../component-selection/current-build/power-rail-filter-parts.json) supplies the 9,900–10,100 Ω window and the 550 V reversal. Prior heat, loss and bias records are listed in [sources.py](sources.py). Use [the China sourcing decision](../../../../brain/records/DEC-023-china-sourcing.md).

## Process

- [sources.py](sources.py) checks pin identities, pickup inputs, archived hashes, heat assignments and the board rule text.
- [decay.py](decay.py) solves the passive two-node model. It separates the exact pickup model from the two conservative source limits.
- [resistors.py](resistors.py) checks backup stress, R17 selection, charging and reverse heat.
- [record.py](record.py) combines those calculations. [test_discharge.py](test_discharge.py) checks them against an independent symmetric matrix solution, source corners, power and energy. It reads the reference names and nominal pad data in [the separate routing trial](../../revision-b-layout/early-feed/branch.py) without executing the board generator.
- [china.py](china.py) reads only named public catalog pages into [china.json](china.json). The explicit sample mode adds missing rows only. No offline check needs network access.

- [compact.py](compact.py) preserves the first 400 V trial and separately checks the three shorter 350 V resistors. Run `"$P" -B compact.py` to replay [their result](compact-350.json).

## Outputs and replay

Keep the [decision](index.html), [results](results.json) and [public receipts](china.json) separate from their source. Use one CPU thread. From this directory set P to the current RenegadeEngineering thermal313/bin/python3 interpreter. Run `"$P" -B record.py` to check the saved result and `"$P" -B test_discharge.py` for independent checks. Use `record.py --write` only for an intentional local recalculation. Treat the reported seconds as mathematical diagnostics.

## Human check

Trace each backup end to its own rail land. A broken R17 solder joint must leave both C12 and a B_PRE discharge arm connected. Inspect the two intermediate nets and the bare leads against the high-voltage spacing rules. Challenge the 400 V limit, installed R17 resistance, external pickup current and common return. Keep the start inhibit active if any condition is unknown.
