# P057 neighbor spacing

## Owner and inputs

This module checks the four film capacitors in Power and Control. Read the [part contracts](../CONTEXT.md), the [filter study](../../current-build/power-rail-filter-parts.json), the [measured drawing gaps](../../../whole-amp/revision-b-layout/power-fit/evidence/spacing.json) and the [installed review](../../../whole-amp/revision-b-layout/installed-heat/evidence/revised.json). The Power owner controls all board and route changes. Keep the four circuits, existing cabinet and hardware holds.

## Process

Compare maximum case outlines, lead drawings and exact manufacturer limits. Keep static, plugged and projected clearances separate. Check current mainland listing data without checkout. Model mechanical alternatives in local Power coordinates only. Do not cut, move, route, order, connect or energize any part.

## Outputs

Read [the review](index.html), [source notes](sources.json) and [receipt](evidence.json). Run [spacing.py](spacing.py) with the cached thermal313 Python, -B and the local LoopViz src path on PYTHONPATH. The default replays all checks. Use --write only to replace the local receipt after source review. Retain the original 440 × 130 mm tray as the first test. A larger bounding box remains an unconfirmed sensitivity.

## Human check

Read C26 to J1105 on both the bare header and the mated plug. Check the gap between maximum adjacent cases. Compare the actual row pitch and pin grouping to the maker drawing. Verify the nearest wall, wire path and upper-board height before treating any alternative as physically possible.
