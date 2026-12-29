# PCB-side plug harness proposal — 22 November 2026

Status: engineering proposal, not a manufacturing release. The panel is not ready to order on the strength of this document.

Corrected requirement FB-089 supersedes the earlier FB-088 interpretation: field cables plug into the PCB. Wires must not be soldered directly to PCB pads. A connector at the pot itself is not required.

Proposed construction: solder insulated stranded wires to the Alpha pot solder lugs, protect each joint with correctly sized insulating sleeving, and terminate the other end in a latched PCB connector. Pot-lug soldering is an engineering proposal permitted by this clarification, not a requirement for an additional adapter board. No custom pot adapter is required. Do not use an Alpha PCB-terminal footprint for the solder-lug variant.

## Mechanical construction

- The pot bushing and nut secure the pot to the metal panel. PCB connectors must not carry knob torque or cable pull.
- Keep each harness inside its pot's functional block. Nine controls return to Main; RV602 returns to Reverb. No control distribution board may silently bridge grounds or combine functional blocks.
- Mount harness clamps on the fixed chassis. Nothing attaches electrically or mechanically to the removable rear wooden panel.
- Cable jacket retention takes the pull load. Connector crimp insulation support alone is not full harness strain relief. Place a screw-mounted clamp before each connector group and retain a controlled service loop.
- Reserve latch-finger access, plug extraction travel, cable bend radius and insulated pot-joint clearance. The current knob/pot envelope does not include these items. The two-row layout is not qualified for this new assembly.
- Keep all cables and mounts outside the drill/bit/chuck access corridors. The user's tool dimensions remain pending. Connector latches must be reachable in the intended service sequence.

## Proposed connector interface

Preferred candidate: Molex Micro-Fit 3.0, four positions, right-angle board header `430450402`, cable housing `430250400`, female crimp `430300008`. These use gold mating surfaces. For ten PCB-ended harnesses, reserve 10 headers, 10 housings and 30 signal contacts, plus assembly spares and qualified shield terminations where required. Nine headers belong to Main and one to Reverb. Current board headers have not been replaced.

Pins/cavities 1, 2 and 3 are proposed for pot terminal 1, wiper 2 and terminal 3. Pin 4 is reserved; it is not a fourth pot terminal or permission to tie any tone-stack node to ground. The schedule records electrical intent only. Final cavity numbering must be verified against the connector drawing from both mating and wire-entry views before wiring. Use straight-through electrical numbering, not an assumed left-to-right visual order.

Micro-Fit polarisation prevents reversed mating. Identical four-way housings can still plug into the wrong pot. This proposal does not provide unique mechanical keys for all ten controls. Physical segregation and approved coding/keying must be resolved during integration; labels alone do not make mismating impossible. Permanently mark both cable ends with RV reference and owning block.

Gold is a candidate for stable low-level contacts in a vibrating assembly, not a claimed tone improvement. A cheaper tin-on-tin alternative is `430450400` plus `430300007`, with the same `430250400` housing. Do not casually mix gold and tin mating contacts. Standard published durability is only 30 mating cycles; this is a service connector, not a frequently operated control.

## Cable, shield and routing

Use insulated stranded conductors compatible with the actual crimp: `430300008` accepts 20/22/24 AWG and insulation diameter no greater than 1.85 mm. Prefer short 24 AWG signal runs subject to purchased wire verification. Conductor material, insulation rating, temperature and capacitance remain release criteria. No exact cable MPN is approved yet.

Evaluate shielded three-core cable for high-impedance pot runs. Cable capacitance can change treble and gain response; include measured/maximum capacitance and final length in the circuit check. A shield is not a signal return. Some tone pots have no ground terminal. Terminate a shield only at its defined quiet reference in the owning block; leave its pot end insulated and isolated unless the reviewed grounding plan requires another bond. Never connect shields to unrelated pot terminals or tie Main and Reverb grounds together through this harness.

If a shield drain uses cavity 4 at the board end, qualify its gauge and insulation support for the crimp. Do not crimp a fine bare drain into a terminal intended for a larger insulated conductor. At the pot end insulate and secure the unused drain. There is no required pot-end plug. A board-end shield drain would add up to ten contacts. No drain attachment is released yet.

Route signal bundles clear of mains, transformer primary leads, heater wiring and rectifier charging loops. Avoid long parallel runs. Cross unavoidable noisy wiring at approximately 90 degrees. Clamps and ties must not crush cable insulation. No adhesive-only tie mounts in the heated chassis. Do not place polymer cable supports next to hot tube envelopes merely because their catalogue temperature sounds high.

## Qualification holds

1. Exact pot purchase suffix, terminal dimensions/view, taper and CW operation; existing 6.35 mm shaft and 6.4 mm knob-bore candidates are not a signed-off stack.
2. Exact header sales drawing, finished plated-hole/slot dimensions, retention holes and courtyard. Published pitch is not enough to approve drilling.
3. Pot-lug joint and insulation sleeve dimensions, board connector mating envelope, support method and cable bend/extraction space.
4. Maximum normal and fault voltage on every pot terminal, including coupling-capacitor failure; required creepage/clearance at connectors, terminations and mounting surfaces. A header's 600 V rating does not qualify the assembly, wire, pot or accessible surface.
5. Exact cable MPN, jacket OD, temperature/voltage rating, bend radius, capacitance and China low-quantity supply. Final path length and service allowance must come from populated CAD, not an invented common length.
6. Exact strain-relief mount, screw length/thread engagement, tie temperature, cable bundle diameter and low-quantity supply.
7. Approved crimp tooling and application specification for the exact wire/contact combination. Candidate Molex hand tool `638190000` requires current applicability confirmation before buying; manufacturer extraction tool `11030043` is distinct from the crimper. A qualified harness supplier can avoid buying an expensive tool for one amp.
8. Board connector adoption, clearances, functional-block grounding, wrong-plug prevention, rear-panel removal and actual electric-screwdriver access.

## Acceptance checks before release

Check 1→1, 2→2, 3→3 continuity for each complete harness and verify insulation between separate circuits. Verify intentional duplicate nets against the schematic, never by intuition. Check CW operation using the actual shaft view. Inspect conductor and insulation crimps against the approved application specification and perform its specified pull test. Check the connector latch retains and can be released. Inspect insulated joints and accessible connector contacts with plugs connected and disconnected. Verify mains isolation and all required dielectric/insulation checks using the project's approved test procedure. Then repeat the populated fit, service access and circuit-response checks with actual cable lengths. No such physical checks have been performed by this research task.

## Placement and wiring evidence

See [placement review](placement-review.md) for component-specific proximity rules and [China wiring evidence](china-wiring-evidence.md) for wire/contact compatibility. These documents do not release an unqualified connector footprint or establish populated cabinet fit.
