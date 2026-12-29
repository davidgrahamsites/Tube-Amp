# Three-board chassis concept — 23 November 2026

Owner: mechanical/electrical integration. Status: packaging proposal, NOT fabrication-ready.

## Task card
Inputs: received cabinet dimensions in ../fit-register.json, current four native board drafts, current user preference for three boards, existing service constraints and placement-review.md in panel-harness.
Process: functional arrangement and construction study only. Output: editable concept SVG and this review. Done condition: understandable placement/removal/filtering explanation with explicit unresolved geometry. Human check: compare the proposed rear withdrawal direction and fixed supports with the empty cabinet. No dimensions may be read from the sketch.

## Proposed construction and ownership
Use fixed cabinet side supports carrying a removable folded-metal chassis. Upper wooden rear cover remains independently removable and carries no electronic load. No telescopic drawer slides proposed. Bolted flanges, brackets and a bench-supported withdrawal sequence are the baseline.

Preferred physical board count: main tube-audio PCB, power-supply PCB, separate reverb PCB. Existing Main/Power/Control/Reverb remain four native drafts; they have NOT been merged. Preserve Control as a named functional block. Investigate locating control logic/relay-drive on a partitioned portion of the power PCB, with separately planned local supply/return paths; audio-switching components stay close to the signal stages they switch. Allocate references/net interfaces before any consolidation. Reverb is low-voltage, but its coil driver is not a universally quiet section; keep driver and recovery loops distinct.

Chassis upper zone: transformer/power-supply end opposite first input/preamp end. Heavy magnetics mount to structural metal, not PCB supports. Output transformer stays associated with output tubes while its coupling to the mains transformer is checked. Tubes use sockets and a separate chassis face with ventilation, touch protection and replacement space; do not place heat-sensitive parts directly in their hot-air path. Aim for oval-slot visibility only after functional fit.

Main PCB inside upper metalwork beside its tube sockets; power PCB in the power end. Reverb PCB on a removable chassis side bracket at the quieter input end, outside the tube heat path; do not assign an unsupported exact elevation. Reserve speaker basket/magnet and cable/extraction volume. Tank at cabinet floor, horizontal/open-side-down per supplier, with suitable protective mounting and plug clearance; final position/orientation requires hum testing. Shielded tank return and separate power/heater harness routes.

Illustration is a functional packaging sketch: board shapes, sizes, heights, rail positions and speaker location are NOT scaled or final. Measured cabinet width 467 mm and clear height 383 mm are reference evidence only. Current four board outlines do not fit on one 467 x 160 mm plane. Three-board count alone does not solve area or component-height constraints.

## Removal and fasteners
Power off, disconnect mains and verify stored high voltage discharged before opening the electronics. Remove wooden rear panel independently. Label/unplug cabinet-side speaker and tank connections as required; retain protective-earth bond on chassis. Support chassis, release its accessible retaining screws, withdraw without snagging knobs, tubes or harnesses, place on bench. Board screws on carrier flanges are then accessible. Actual driver envelope remains unknown; no drill-access approval. The diagram arrow is a proposed route, not a swept-volume check.

## Filtering status and design
The schematic already contains filtering/bypass components; do not claim these were absent or physically built. Reverb C610–C615 are local supply bypasses; Control C351–C353 are logic/supervisor bypasses. Placement/return-loop qualification and the C353 package/type correction remain open. Preserve original tube supply behavior when reviewing stage decoupling rather than adding arbitrary capacitance/chokes.

Use reservoir/smoothing and stage supply decoupling for ripple; local capacitors close to IC supply pins for fast current loops; local relay flyback suppression; short grid-stopper/socket connections and deliberate heater routing/reference for susceptibility/hum. A mains EMI filter is a separate unselected option requiring current, leakage, earth and insulation qualification. It cannot substitute for transformer separation/orientation or return-current design. Metal partitions do not automatically shield low-frequency magnetic hum.

Sources checked 23 November 2026: [Valve Wizard grounding chapter](https://www.valvewizard.co.uk/Grounding.pdf), [TI OPA2134 sections 7.3–7.4](https://www.ti.com/lit/ds/symlink/opa2134.pdf). See [existing reference-specific placement requirements](../../../panel-harness/placement-review.md).

## Fabrication cost
No quote obtained and no files uploaded. PCBWay advertises single-part laser-cut/bent sheet-metal prototypes and CAD-dependent quoting: https://www.pcbway.com/rapid-prototyping/sheet-metal/ . This confirms a manufacturing route, not a price for our chassis or mainland RMB delivery terms. Price requires actual material, thickness, blank size, bends, holes, threads/inserts, finish and quantity.

Cost-oriented proposal: folded tray plus simple brackets, normal fasteners, no welded enclosure or telescopic slides unless fit/load testing proves necessary. Quote bare functional metalwork separately from decorative printed panel, and one unit separately from five. No numeric budget is represented as supplier evidence.

## Next checks
Final speaker/magnetic/socket envelopes; metal strength under transformer weight and carry loads; insulation and earth details; thermal/ventilation check; board and connector envelopes; tube/knob clearance during rear removal; full tool approach; tank plug clearance and hum orientation; current return-path review; then supplier drawings and a like-for-like RMB quote. No native schematic/PCB or mechanical dimension register changed in this concept task.
