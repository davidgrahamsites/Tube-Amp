# PCB guidance integration findings

Owner: delegated PCB research worker. Date: 2026-11-21. Status: source/applicability review only; no CAD edits, upstream execution, board validation or fabrication release.

## Source identity and scope

Inspected [zhbi98/pcb-layout-design at f316a68016443b4a43d8813d4ab1062eeff29243](https://github.com/zhbi98/pcb-layout-design/tree/f316a68016443b4a43d8813d4ab1062eeff29243), committed 2026-09-25. The [source manifest](source-manifest.json) records the nine inspected files, their Git blob hashes, section locations and pinned URLs. The K230D case and its images/inventory were excluded.

License: GitHub repository metadata returns `license: null`; the complete recursive tree has no license/copying file; pinned LICENSE retrieval returns 404. README gives local installation directions but no redistribution license was located. Integrate independent, attributed synthesis and links rather than publishing copied upstream prose. No upstream installer or code was run. Reject README's unsupported claim that README must be deleted for Codex skill discovery; it is irrelevant to this integration.

The entry skill explicitly starts after schematic design and footprint assignment. It supplies PCB constraint and review organization, not the schematic-readability method requested by the user. The separate pcba-design-skills research must own that method.

Existing local dossier: [external-guidance comparison](../../../../engineering/whole-amp/pcb-measured-r/review/external-guidance-comparison-2026-11-21.md). Its observations remain prior audit evidence, not new checks performed here.

## Adopt, adapt, reject

| Disposition | Rule to integrate | Upstream source and boundary |
|---|---|---|
| Adopt | Snapshot current native files, dependencies, fixed objects, existing rule values and DRC baseline before edits. Preserve valid settings and record every justified change. | SKILL §§3,6; manufacturing §§3–4. No replacing existing rules with template defaults. |
| Adopt | Follow actual pin/net paths and local functional stages; each part has an adjacency or separation reason. Route the most constrained complete loops before ordinary connections. | layout §§2–2.1; stackup §§4–5. Paper coordinates are not PCB placement instructions. |
| Adapt | Preserve Main, Power, Control and Reverb ownership while reviewing every crossing and complete current return through the harness. Keep six tubes and the accepted dry/reverb topology. | layout §2; signal §1. A functional block can contain distinct noisy and quiet regions. |
| Adapt | Judge bypass and feedback by actual pin-to-capacitor-to-return copper, not centroid proximity. Use exact-device dielectric, capacitance, package and placement requirements. | stackup §4; signal §§1,3; TI evidence below. |
| Adapt | Relay contact placement serves the switched signal path; suppressor placement serves the coil loop. Review both, including driver wiring and common returns. | layout §2.1 classifies relays as switched-current paths; exact amp repair is a project-specific addition. |
| Adapt | Derive width and spacing from actual current, heat, drop, voltage and fabrication inputs; enforce them with rules that native DRC really checks. | manufacturing §§3.1,4,6; stackup §5. No generic per-amp width or via-count rule. |
| Adapt/add | Inventory every hole, its intended lead/fastener and finished geometry. For non-round leads, compare maximum cross-section and tolerances against the minimum finished aperture. | manufacturing §§1,8 supplies general fabrication framework; explicit containment calculation is a local addition. |
| Adopt | Inspect final copper fill, neighbors, fixed geometry, connections, layer views and manufacturing exports; record pass/fail/pending/not-applicable separately by check. | review §§1–5. Zero DRC is not thermal, safety, fit, noise or performance approval. |
| Reject for this amp | Automatic four-layer conversion, DDR/RF matching, one-size ground splits, low-voltage spacing defaults, treating 45-degree bends as proof of better sound. | These would exceed upstream's own conditional boundaries. Keep the user's 45-degree/arc requirement, supported as geometry policy rather than measured EMI performance. |

## Concrete additions for the amplifier

### 1. Every finished hole has an evidence row

Use: board, ref/pad, MPN or fastener, manufacturer drawing/revision/view, round/rectangular/oval lead geometry with maxima and pitch tolerance, finished aperture shape/dimensions/tolerance, plating, annular ring, orientation, manufacturing capability, containment result, evidence gaps.

For a rectangular lead of maximum width w and thickness t, a sufficient centered circular-hole screen is:

`minimum_finished_diameter >= sqrt(w_max² + t_max²) + required_diametral_assembly_allowance`

This is a geometric screen, not a universal fabrication allowance. Include positional/multi-lead tolerances and solder/process requirements. For true oval or other profiles, use the specified maximum profile; a bounding rectangle is conservative, but do not call it the actual oval. A slot needs full rounded-end containment, length/width minima, rotation, plating and registration tolerance. Separate tool drill size from finished plated-hole size. No automatic slot conversion.

The selected BOM identifies K1/K2/K3 as G5V-2-H1 DC12. [Omron's retained G5V-2 manufacturer PDF, dimensions page 3](https://omronfs.omron.com/en_US/ecb/products/pdf/en-g5v_2.pdf) specifies eight 1 mm mounting holes in bottom view. This supports a manufacturer footprint target, not approval of a native footprint or proof that nominal pin widths are maximum tolerances. The current Omron-hosted K046-E1 URL redirected to an inaccessible Aratas URL during this check; do not claim its latest drawing visually checked. Compare exact ordering variant, bottom/top numbering, pitch and supplier's minimum finished hole before closing the relay row.

Mounting holes need fastener shank/head/washer, electrical isolation if required, underside hardware and tool approach/withdrawal envelopes. Tube/socket mounting and tube removal remain part of the common assembly.

### 2. Complete current paths determine trace widths

Create one budget per path segment, not just net name: sustained/RMS and peak current, startup/fault duration, copper thickness, layer, ambient, temperature rise, voltage drop, width/length and return. Include capacitor charging pulses, heaters, B+, bias, low-voltage supplies, coil drive and output paths as applicable.

Trace the smallest effective section through pad entries, necks, thermal spokes, vias, connectors and harness. Existing 0.30–0.60 mm traces and the 5.5 mm HV custom rules are preserved draft evidence; neither is independently qualified by this research. Board-fabrication copper and the complete operating envelope remain necessary inputs.

[KiCad 10's netclass documentation](https://docs.kicad.org/10.0/en/pcbnew/pcbnew.html#net-classes) explicitly separates preferred routing widths from enforced limits. Encode required minimum/maximum widths in applicable custom rules, confirm rule resolution on actual items, and retain DRC severity coverage. Clearance and creepage need separate voltage/environment/material evidence; never import upstream's low-voltage 0.20 mm example into HV rules.

### 3. Bypass and relay repairs require electrical plus physical closure

The prior audit reports distant supply capacitors and C353 selected as film. [TI TPS3808 Rev.N §8.4.1](https://www.ti.com/lit/ds/symlink/tps3808.pdf) calls for a nearby 0.1 µF ceramic and low-impedance VDD connection. Resolve exact U3, select the dielectric/package, then check the actual supply/return loop. A value match or moving the wrong part does not close this finding. Do not change the reset threshold as a side effect of layout work.

Prior audit F03 places D331/D341 on Control while K1/K2 are on Main and K3 on Reverb. A local suppression repair should keep coil recirculation at each relay, with correct clamp polarity and ratings, while preserving the intended common-driver logic. If parallel coils need one diode per coil, assign explicit references and update circuit, ports, BOM, native sheets and PCB together. Do not silently move a shared diode and assume all three coils are protected.

Check driver drain stress including interconnect overshoot, release time/contact sequencing, startup/reset state and audio switching noise. A changed clamp voltage or driver is an electrical change requiring separate evidence, not presentation-only maintenance. The existing [low-voltage dossier](../../../../engineering/component-selection/evidence/electric-lv-parts-2026-11-21.md) already identifies supervisor and MOSFET worst-case holds; nominal simulation must not erase them.

### 4. Preserve meaningful mechanical constraints

Use the shared cabinet and fit register. Keep fixed mounting geometry, independent rear-cover removal, thermal/speaker/tank/cable envelopes, replaceable sockets and screw access. “Locked in KiCad” is not proof of user-confirmed position. Missing actual drill-tool dimensions or populated fit stay pending while independent electrical work proceeds.

## Integration acceptance and handoff

Recommended reusable reference interface: one PCB review checklist taking current revision, constraint baseline, part evidence and mechanical contract, returning scoped findings and required validation. Do not copy this project's part choices or numeric drafts into global defaults.

For each adopted item retain source, applicability reason, action, check and exception. Native artifacts and their electrical changes remain owned by the integration agent. Required closure includes electrical-checkpoint connectivity/parity, later presentation-only comparison against that checkpoint, native ERC/DRC and per-layer visual review. This dossier itself creates no new engineering pass.

Root agent owns shared decision/status/catalog updates and global-skill installation. This worker changed only this evidence folder.

