# Renegade · Working electrical revision B

For FB-469, use the [preamp cutoff trial](sequence-protection/start-slew/CONTEXT.md) and the [spring control checks](reverb-desk/CONTEXT.md). Keep model trials separate from issued drawings.

Owner: Whole amplifier integration. Own the desk corrections for FB-363.

## Inputs
Use the [review](../design-review/index.html), [video checks](../../circuit-workflow/mselectronic.html), [electric build](../../../BUILD_VARIANT.md) and the 18 [task definitions](../../../plans/renegade-working-prototype/tasks.md).

## Process
Preserve the 600R-1 baseline, three physical drafts and earlier evidence. Compare every proposed change with the named reference. FB-384 resumed board work in [B1](../revision-b-layout/CONTEXT.md). Keep the original boards and measurements intact. Hold releases, purchases and workshop work. The owner handles bench measurements.

## Outputs
Use the [baseline](evidence/baseline.json) to identify what was reviewed. Keep programs separate from run records. Treat all new electrical choices as unqualified development candidates.

## Human check
Compare the revision letter and load on the drawing with the run record. A revised schematic must never be used as proof that its matching PCB has been updated.

Read the [working report](index.html). Use the [interfaces](interfaces/CONTEXT.md), [signal](signal/CONTEXT.md) and [power](power/CONTEXT.md) owners. The [offline checks](tools/CONTEXT.md) write to [evidence](evidence/CONTEXT.md).

Follow the [Reverb drawing check](drawings.html) and [CAD module](cad/CONTEXT.md). Keep the saved B studies separate from all native boards. The JR6 harness correction supersedes the former matching-number instruction.

T09. Read [the removable interfaces](harness.html). Keep the [contact check](evidence/wire-check.csv) blank as issued. Use a separate file for measurements. Check the [harness process](harness/CONTEXT.md) after a change to a drawing or a contact.

T05. Start the disconnected check at [the Rigol worksheet](loose.html). Use the [input wiring graphic](mable-input.svg) for the loose transformer. Match each face to the owner’s tab photos. Confirm both returns at 0 and the load across P1 and B+. Render the PNG with rsvg-convert for chat. FB-474. Use the [output wiring graphic](mable-output.svg) to check both probes. The [input picture](mable-input-clips.png) and [output picture](mable-output-clips.png) use the December 26 photos in component-selection/evidence as references. Each setup needs a separate illustration with every wire. Check the tab numbers against the diagram. Keep artwork separate from bench evidence. Keep the battery drawing separate. The controls accept drafts and calculated reading limits only. Do not connect a scope ground clip to B.

T05 desk decision. Apply the [fixed-trim limits](filter.html), [J4 transfer sequence](settling.html), [permission clock](phase.html) and [two-switch record](mute.html) together. Use the [screen supply revision](screen.html#separation) when evaluating T06. Keep new component leads separate from the order forms.

## Compare current sensing and return parts

Read the [shunt study](shunt-parts/index.html) with the [winding comparison](repeat-check.html). Keep the [return parts](return-parts/index.html) separate from the measured loose transformer.
