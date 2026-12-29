# Keitark schematic-humanizer research

Research date: 2026-11-21. Owner: schematic-readability research worker.
Scope: evaluated reference evidence for integration into the existing Circuit Design Skill Ladder. This is a proposed adaptation, not a CAD completion or electrical approval.

## Verified source and license

Exact skill name: `schematic-humanizer`.
Exact upstream path: `.agents/skills/schematic-humanizer/SKILL.md`.
Repository: [Keitark/pcba-design-skills](https://github.com/Keitark/pcba-design-skills).
Pinned commit: `d41e9996f052016727403236cf0f7476f8f23a1b` (main when retrieved; commit dated 2026-07-18, “feat(pcb): add connector-stack and fanout gates (#18)”).
[Permanent skill source](https://github.com/Keitark/pcba-design-skills/blob/d41e9996f052016727403236cf0f7476f8f23a1b/.agents/skills/schematic-humanizer/SKILL.md).

The full skill is preserved in `schematic-humanizer__SKILL.md`, alongside every skill reference and its comparator as inert text. `source-manifest.json` maps all 15 saved files to exact upstream paths, URLs, Git blob hashes and local SHA256 values. Local source bytes were verified against the pinned Git blob hashes. No downloaded script was executed or installed.

Code and original documentation are MIT, copyright (c) 2026 keitark; retain the MIT notice with copied or substantially adapted material. The nescart case-study/banner image assets are separately CC BY-SA 4.0. None of those image assets were downloaded or incorporated. Preserve this distinction if future visual examples are reused.

## Adopt into the existing ladder

| Rule | Concrete integration |
|---|---|
| Correctness and readability are separate gates | L3 must report circuit/ERC evidence, exact connectivity evidence and every-sheet visual evidence separately. None implies the others. |
| Establish an adapter before editing | Identify active native revision, libraries, protected boards, native export command, comparator fields, ERC command and renderer. Log their versions and limitations. |
| Preserve the real before state | Export native XML connectivity, ERC and all-sheet renders before edits; hash protected files. Do not synthesize a dramatic before image. |
| Arrange by functional flow | Prefer left-to-right input → stage/control → output; supplies above and returns below where that accurately depicts the circuit. Give each sheet a clear functional title and recognizable circuit topology. |
| Make nearby relationships visible | Use native local wires between stage devices and their supporting parts. Rotate connector pins toward the served circuit. Labels primarily cross sheets or avoid genuinely long, confusing wires. |
| Avoid maximizing wire count | A long looping wire is worse than clearly paired labels. The upstream checklist explicitly rejects wire count as the goal. |
| Require drawing hygiene | Grid alignment, orthogonal routes, deliberate junctions, whitespace, readable references/values, and no wire-under-symbol/text, ambiguous four-way crossings, stacked labels or clipped notes. |
| Inspect every rendered page | Export every sheet to PDF and readable PNG, then inspect full pages plus relevant dense crops. Record each page and crop rather than claiming “rendered” means “reviewed.” |
| Recheck after adding notes | Notes can introduce collisions. Render and review again after final annotations. |
| Classify layout guidance | Short local callouts use [SPEC], [TARGET], or [TBD-MEASURE]; calculations and full source URLs live in companion records. |
| Prove preservation | Compare exact component identity and named-net (reference,pin) membership with the same native adapter, compare ERC findings, and prove protected artifact hashes unchanged. |
| Track stale evidence | Circuit, footprint, placement or routing changes invalidate downstream evidence at the affected scope. A previously passed gate cannot survive an unreviewed change. |

Source details are in preserved `schematic-humanizer__references__adapters.md`, `schematic-humanizer__references__visual-audit-checklist.md`, `schematic-humanizer__references__visual-audit-record.md`, `schematic-humanizer__references__layout-handoff-annotations.md` and `docs__artifact-contracts.md`.

## Adapt for the six-tube native KiCad amplifier

1. **Native edits own this revision.** The upstream generator rule is conditional. Local `engineering/whole-amp/reverb-600/cad/NATIVE_EDIT_GUARD` says preserve manual edits and do not regenerate in place; the whole-amp guard also protects manual board edits. Read current native files, modify them with supported tools, and retain protected PCB hashes. An old generator must not overwrite this work.
2. **Separate electrical E from presentation P.** If authorized circuit fixes occur first, record baseline B → reviewed electrical revision E with explicit intended deltas. Then require exact E → final presentation P equality. Never compare B to P and dismiss all differences as drawing cleanup. Preserve values, device identity, footprint identity, references and net memberships in the comparison.
3. **Use tube-stage topology.** Draw grid input/coupling, plate load/supply, cathode resistor/bypass, interstage coupling, feedback and output stage as recognizable local circuits. Show tone networks, reverb send/recovery/mix, rectifier/filter chains, relay coils/drivers and their support parts with local connections. Do not blindly copy the upstream MCU/memory-centric example grouping.
4. **Preserve unit and heater identity.** Multi-unit tube symbols require unit suffixes, pin numbers and heater/cathode/plate/grid correspondence to remain legible. Check symbol units and hidden/power pins against native libraries as well as the exported pin membership.
5. **Use the actual 18-sheet native hierarchy.** Inventory the actual page count and filenames, including root/index. Match rendered PDF page count and visual-audit rows to that inventory. Functional sheet rearrangement is optional; improving the existing pages can avoid gratuitous hierarchy/net-name churn. Cross-sheet endpoints need matching names and destination references.
6. **Exact offboard connectors remain a separate semantic check.** Netlist equality can preserve a wrong connector. Check pin number, net, device side, mating view, channel/polarity, and exact harness/terminal identity against the selected source records. A label saying “heater” or “tank” is insufficient evidence for connector correctness.
7. **Do not invent buses.** Address/data buses in the upstream examples are irrelevant unless this amplifier truly has a repeated logical bus. Heater, plate, screen, bias, signal return, chassis and safety earth must remain distinguishable; merging similar names for visual convenience can change the circuit.
8. **Adapt dense crops.** Inspect tube units, tone-stack junctions, relay suppression, offboard harnesses, reverb op amps/support parts, rectifiers, filter chains, bias and heater supply branches. Render every sheet, not just the “interesting” audio sheet.
9. **Preserve evidence honesty.** Readability does not verify tank impedance, tube ratings, exact part packages, conductor current capacity, EMC, isolation, fit or build readiness. Use existing project sources and the appropriate circuit/PCB/mechanical checks for those claims.
10. **Keep ICM ownership.** Use the current engineering module's evidence/review locations and expose a small audit schema. Do not create an unrelated hidden `.pcba-workflow` authority or adopt the whole upstream eight-skill manager. The integration request concerns the existing Circuit Design Skill Ladder.

## Comparator: useful scope and limitations

The upstream `compare_connectivity.py` was read in full but not executed. It accepts KiCad XML or canonical `schematic-connectivity-v1` JSON. For components it compares reference keys and value/footprint/device strings; for nets it compares names and sets of (reference,pin). It rejects duplicate component references/net names/net nodes and a pin assigned to more than one net. It ignores net code, coordinates, timestamps and sheet paths.

This is a useful baseline, with important limits:

- It compares whatever the native exporter supplies, not an independent complete symbol-pin inventory. Missing unexported pins, hidden-unit mistakes, no-connect markers, and excluded/DNP fields need native/ERC or separate checks.
- It does not compare datasheet links, tolerances, voltage/power ratings or additional properties; equal connectivity is not equal engineering metadata.
- It trims leading/trailing string whitespace despite describing exact identity. Case remains significant.
- An unnamed net's generated name can change after edits, even when membership does not. Do not silently ignore names to force a pass: investigate, retain names where possible or document an explicit intended naming delta outside the pure E → P presentation proof.
- Moving sheets may change qualified hierarchical net names. This is another reason to retain the current hierarchy during initial readability work.
- It does not validate drawing readability or exact connector semantic correctness.
- Native XML export must explicitly request the XML format; upstream warns KiCad's default netlist dialect is different. Confirm current installed CLI help before invoking.

Recommended integration is to retain the canonical contract and build/use a reviewed local comparison path with explicit limitations. Copying the script would require preserving the MIT notice, review and local tests; installation/execution is outside this research scope.

## Concrete visual acceptance record

For each actual sheet, record source filename, title, output render hash/path, full-page inspection result, relevant crop paths and result, findings/fixes, and final status. Add top-level native revision/tool versions, baseline/final component/net/membership counts, exact E → P result, ERC before/after, protected board hash result and limitations.

A page passes only after a reviewer can trace its local function directly without reconstructing label-to-label relationships. No visible overlap, ambiguous junction, clipped value, obscured pin, or apparently disconnected local support circuit may remain. Layout annotations must not hide the signal path. Report failures as failures and retain existing independent electrical blockers.

## Review and checks

Research used full-text upstream sources and the local native-edit guard. No engineering artifact, installed skill, shared feedback register or catalog was changed by this worker. The parent integration agent owns project-wide status/catalog updates. A scoped ICM check and preserved-source hash validation are recorded in `verification.txt`.
