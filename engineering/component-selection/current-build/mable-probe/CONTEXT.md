# One P6100 on a loose Mable transformer

Owner: component selection. FB-300 is a single bench illustration and a local HTML guide. One drawing cycle covers a plug, a transformer, three leaded load parts and one passive probe. No amplifier CAD input changes.

## Inputs
Read the [test and hand-wired load](../1608a-bench-parts.html#mable-first-test), [supplier values](../mable-supplier-2026-12-07.json) and [scope setup](../../../scope-link/setup.html). The user selected the three-contact male screw plug in a Tmall screenshot. Actual screw order and transformer wire colours remain unknown.

## Process
Edit hookup.svg as the electrical drawing. Names on the posts identify nodes. Coordinates are view units from top left, with right and down positive. Physical scale and pin positions have no authority. Render the master with rsvg-convert. Use ImageGen for the illustrated edition. Check each wire and full label against the SVG before publishing. Preserve the earth lead from the probe body to the clip in both panels.

## Outputs
index.html owns the procedures, references, zoom controls and nominal calculation. mable-hookup.png is the illustrated plate. hookup.svg remains the editable master. visual-audit.json records the check against the test instructions. No firmware, netlist or physical readings are generated.

## Human check
With all connections isolated, trace L to 8 and sleeve to 0. Verify that R, 4 Ω and unused taps are open. Trace three parallel paths from P to B. Verify continuity to the plug contacts and check the load separately. Compare both probe drawings to the markings on the actual sample. Check probe condition and compensation before relying on the scope.
