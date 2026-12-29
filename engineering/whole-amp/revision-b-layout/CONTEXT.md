# Renegade electric board design · B1

Use [the B1 fit and parts check](build-review/CONTEXT.md) for FB-469. Its inputs are the three fitted review boards. Keep the wider supply feed trial separate.

Owner: PCB integration. The owner authorized layout in FB-384 on December 26, 2026.

## Inputs
Use [the current decision](../../../brain/records/VAL-085-layout-restart.md), Revision B circuit sheets, electrical and harness records, the three earlier chassis outlines and the project design imperatives.

## Process
Keep Main, Power and Control, and Reverb separate. Treat the output transformer as working for layout only. Map removable interfaces. Generate a separate KiCad project for each design. Check pin order, bodies, screws, track width, paths, insulation and circuit identity. Match all components to the China sourcing list. Allow several placement and routing passes.

## Outputs
Start at the [board viewer](index.html). Use the [heat maps](flow.html) for the FB-392 analysis. Read the [board heat findings](findings.html), [device comparison](devices.html) and [separate loss tests](loss-tests.html). Use the [coupling test](thermal-method.html#transfer) to compare heat transfer between pads. Check the [plug list](parts.html) and [tray fit](fit.html). Use the [bridge comparison](heat.html) for the two conducting paths. Keep editable pairs in cad. Keep generation code separate from decisions and evidence. Completion requires three populated, connected board projects, source comparisons, native checks and an explicit list of outstanding risks. Physical fit, winding ratings, operation and supplier sign-off remain separate. No orders or fabrication release.

## Human check
Open each project. Follow the high voltage conductors and their returns. Check the feedback tap before the selector, remote components, separated tank returns, grounded jack contacts, harness plugs and tool paths against actual parts.

## Drive and reverb heat

Compare [Drive trials](drive-heat.html), [EL34 losses](screens/index.html) and [wet control](wet-settled.html) to the matching profile, board and fixture. Rebuild the trial only in a private folder. Confirm both KiCad file hashes and check the two resistor branches independently. Keep B1 unchanged.

## Compare the rectifier layouts

Use [the matched heat results](plug-heat.html) and [the wider copper](spread/index.html) together. See the [regulator cooling study](cooling/index.html) for the separate heat sink conditions. Verify the PCB identity before using a heat map.

## Power review candidate

Check [the Power project](power-review/CONTEXT.md) and [the native receipt](evidence/power-review.json). Use [the clearance study](clearance/index.html), the [parts report](can-parts/index.html) and the [two heat sink calculations](cooling/full.html) for this decision. Keep B1 and the proposed project distinct.

## Main board over C29 and C30

Check [the paired Main trial](main-review/CONTEXT.md), [its receipt](evidence/main-review.json) and [the centered fit](fit/vent/centered.html). Keep the [seal study](seal/index.html) and [capacitor heat](can-heat.html) separate from the board check. The 0.50 mm trial remains outside the initial clearances.

## Review set with wider ground clearance

Open [the current review set](index.html#wide-review). Use the six-layer wider Main over the revised eight-layer Power and Control board. Keep Reverb on its original four layers. Compare the earlier centered trial through [its current study](vent-current/index.html). Keep the auxiliary bridge calculation and main rectifier work distinct.

## Circuit heat and links

Start at [the circuit comparison](review-heat.html#sheet-study). Check the [35 mA supply trial](cooling/step35.html) and the [link and layer trials](crossings/index.html). The heat inputs and layer decision concern the present design. Alternative power loads and cut boards remain separate.

## Combined board fit

Open [the latest review set](mated.html). Check [the native projects](mated-review/CONTEXT.md) against the [assembly records](installed-heat/CONTEXT.md). Keep the earlier drawings and their heat comparisons identified by board hash.

## B1-T plated holes

Use [the selective teardrop revision](teardrop-review/CONTEXT.md) for FB-518 and FB-519. See the [design checks](teardrops/CONTEXT.md). Keep mated-review as the B1 reference for the existing fit and ground records.
