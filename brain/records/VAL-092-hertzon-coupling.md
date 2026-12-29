---
id: VAL-092
type: validation
domain: pcb
status: documented
updated: 2026-12-27
---
# T05-K switching pickup at U2

## Claim and revision
FB-480 follows [the four-board import](VAL-091-hertzon-import.md). Check the six copper repairs first. Use only the separate T05-K return board for the local field model.

## Method
Use the [local replay](../../engineering/whole-amp/return-carrier/switch-coupling/CONTEXT.md) and [Hertzon 0.4.28](https://github.com/c8501024/Hertzon/releases/tag/v0.4.28). Compare the imported copper with the KiCad source and layer plots. Compare the two 50 Ω drive patterns on two meshes.

## Actual result
All six boundary checks passed. Both sweeps finished six points. Memory stopped each adaptive run after one pass. The largest change was 13.94 dB. Neither run established convergence.

## Evidence
Read [the field report](../../engineering/whole-amp/return-carrier/switch-coupling/index.html), [the copper checks](../../engineering/whole-amp/return-carrier/switch-coupling/index.html#copper) and [the calculation](../../engineering/whole-amp/return-carrier/switch-coupling/index.html#math). The [installation record](../../engineering/whole-amp/return-carrier/switch-coupling/evidence/installation.json) and [MCP checks](../../engineering/whole-amp/return-carrier/switch-coupling/evidence/mcp.json) cover the local software only.

## Scope and follow-up
Keep the routing and release holds unchanged. Check the small differential response over successive passes before comparing layouts. Use the loaded circuit and physical evidence to assess noise. No board was modified or tested.

## FB-483 and FB-489 · Use 20 kHz for the audio limit
Use [the loaded circuit and section comparison](../../engineering/whole-amp/return-carrier/switch-coupling/sections/index.html) for the current answer. The earlier high-frequency trials concerned edge coupling. They do not describe the audio band. The owner set the upper audio frequency to 20 kHz. The pad-only trial was interrupted after 20 passes.

Both 20 kHz sections met the solver limit. Neither established stable differential pickup. The two cuts keep all four ports. Their open ends change the electrical paths. Keep K unchanged. The loaded return replay matched all 90 stored responses. Check actual loaded gain and fitted values before release.
