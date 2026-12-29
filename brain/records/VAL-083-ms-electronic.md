---
id: VAL-083
type: validation
domain: cross-domain
status: documented
updated: 2026-12-25
---
# Four MS_Electronic lessons before desk corrections

## Scope
FB-364 and FB-365. Checked the four public items on the [Videos tab](https://www.youtube.com/@MSElectronic.Official/videos) before work on FB-363. Read the complete English automatic captions. Checked selected frames across all 45 chapters. No assessment of audio, medical use or measured amplifier performance.

## Evidence
[SRC-016](../../sources/mselectronic/manifest.json) records the video IDs, caption hashes and sample locations. The [application review](../../engineering/circuit-workflow/mselectronic.html) links the individual screens. The [calculation](../../engineering/circuit-workflow/tools/mselectronic.py) reproduces the [illustrations](../../engineering/circuit-workflow/evidence/mselectronic.json). The 60 mHz screen resolves the caption error. The ideal high-pass model differs from the displayed gain by 1.68%.

## Decision
Include the probe impedance in the return model. Check both K3 release paths and switch storage. Keep stage headroom, interference and calibration visible. Keep T05 and contact timing open. PCB work remains paused.

## Reuse

Use [measurement checks](../../engineering/circuit-workflow/tube-amp-design-skill/references/measurement-checks.md) for probe loading, stage headroom, relay release and sample errors. The [skill receipt](../../engineering/circuit-workflow/evidence/tube-amp-skill.json) covers the project and installed copies. Keep high-voltage work and layout on hold.
