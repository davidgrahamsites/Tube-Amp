# Power slot and mounting allowances

## Owner

Compare the checked early board and its two slot trials. This module reads board files only. [Early feed](../early-feed/CONTEXT.md) owns the native boards and tool reports. [Early discharge](../../revision-b/early-discharge/index.html#compact) owns the part ratings. Never use this geometry check to release a board or authorize a physical test.

## Inputs

- Start at the [earlier slotted board](../early-review/power/PowerControl_B.kicad_pcb), SHA-256 prefix af0642679398. Use the [existing geometry reader](../early-space/CONTEXT.md), its [slot bound](../early-space/slot_plan.py) and the [spacing table](../../revision-b/rules/spacing.py).
- Retain the first offset trial, 301cdda52092, as a numerical control. Its temporary native tree can be retired. The [Disk board](../slot-review/power/PowerControl_B.kicad_pcb), 96379a328e22, and [native identity](../early-feed/evidence/slot/identity.json) bind the final comparison.
- Use [MF0207 dimensions](../../revision-b/early-discharge/compact-350.json), the [PAC05 lead drawing notes](../../revision-b/early-discharge/index.html#parts) and the nominal front courtyard radii. Hardware remains open.

## Process

`variant.py` prepares the proposal in memory. `reserve.py` checks distances, placement and isolated wire assumptions. `budget.py` compares both coordinate sets and hypothetical errors. `readback.py` independently checks the saved copper, slots, holes, ground planes, local front boxes and stack. `table.py` makes the fixed-pair list. `figure.py` plots the local In1 fill and selected copper. `test_budget.py` checks the results and independent equations.

Count each local unequal-net pair with overlapping layers once. Select B_PRE, B_EARLY, EARLY_A, EARLY_B and HREF cores that intersect X = 0–85 mm and Y = 0–82 mm. Search the whole board within 12 mm of each selected feature. Keep fills separate. A track bend may contribute two segments at the same pad. The centerline lower bound assumes each guaranteed interval remains open through the board. It adds no credit for the slot tips. A reference fill reused at new positions serves only as a rejected control.

## Replay

Run in this directory with one CPU lane. No KiCad jobs or simulations are needed.

```sh
C="$HOME/Library/Caches/RenegadeEngineering/current"
P="$C/thermal313/bin/python3"
export PYTHONPATH="$C/loopviz/src" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
nice -n 18 "$P" -B budget.py
nice -n 18 "$P" -B readback.py disk --board ../slot-review/power/PowerControl_B.kicad_pcb
nice -n 18 "$P" -B table.py
nice -n 18 "$P" -B figure.py
nice -n 18 "$P" -B test_budget.py
```

The default commands compare saved evidence. To replay the first trial when the exact temporary file is available, pass its board path to `readback.py offset --board`. The parser uses a content match if the path is omitted. `--write` replaces only the named generated record here. Keep the two native board identities distinct.

## Outputs

Read the [review](index.html) and [plan view](slots.svg). Follow [plan.json](plan.json), [offset.json](offset.json), [disk.json](disk.json) and [pairs.csv](pairs.csv). All dimensions are mm unless labeled otherwise. The 0.25 mm planning allowance holds at lands and mounting disks. It does not extend to all fixed tracks.

## Human check

Trace the R551.2 to R521.2 route around the end of slot 1. Check both sides of the In3 passage and the two HREF bends. Compare the bare bore, projecting washer, exposed leads and ground fill separately. Verify supplier tolerances, insulation and heat before release.
