# Journal figures

Owner — design journal. Inputs are project schematics, mechanical evidence and recorded test results. Keep source-linked illustrations here when an existing figure cannot be referenced directly. The tools folder owns the rendering programs. Human check — follow each figure to the full drawing or result and verify the part, operating condition, quantity and units named in the caption.

Keep schematic and board geometry on solid black in the image itself. Verify that nets remain visible from pin to label. Captions link to source sheets or measurements. The coverage register records the illustrations actually present at each reading location.

The CB-437 bias drawing depicts the proposed circuit. The cathode bar faces the original negative source. Verify the separate upstream detector lead and both held grid-return branches against the simulated deck.

The CB-438 capacitor-test drawing identifies the upstream bias source, shared grid-return bus, reserve terminal and current shunt. Compare its four measurement taps with the fixture and verify the test load opens in series with the 20 kΩ resistor.

The R605 Reverb board reading copy frames the 160 × 100 mm outline with a 3 mm border on every side. Check all four corner mounts, the R605 pads and the colored trace layers against the original KiCad plot.

The CB-439 drawing, independent-grid-bias.svg, shows the original and paired startup isolation paths on opaque black. Follow pin 14 to audio ground and pin 11 through the divider to the EL34 grid bus. The two-junction inset is the separate fault-tested variant.

The CB-440 illustration residual-monitor.svg traces B_RAW, HV_CAP_MID, B_SCREEN and the proposed limited screen rail. Open the SVG directly and follow C29 to C30, then compare each capacitor voltage with the whole-bank reading in the adjacent graph.

The CB-441 illustration return-equalizer-parts.svg is drawn from the canonical equalizer model, with endpoint values cross-checked against `engineering/whole-amp/tools/check_return_equalizer.py`. It is an explanatory circuit map, not a KiCad schematic. The endpoint labels name connected nets. Its lower panel marks the 91 pF trial in EQ1 against the CB-387 82 pF baseline. Verify the topology at the model source and use the linked tolerance plot for results.

The CB-441 follow-up drawing return-winding-load-check.svg shows the unpowered isolated 1608A model fixture. Drive the 16 Ω winding; apply the 200 kΩ and 2.74 kΩ high-side fit loads one at a time, then check the fit with 49.9 kΩ in parallel with 2.7 nF. The model includes a 10 MΩ / 12 pF probe. Verify the schematic against `engineering/whole-amp/tools/check_return_winding_test_loads.py` and make clear that no hardware measurement is claimed.

The CB-445 drawing `return-winding-forward.svg` compares two deliberately constructed forward-equivalent models. Both use an 8 kΩ source on Blue–Brown and a 16 Ω load on Black–White with the same turns ratio and winding copper. A puts Ls in series with the low winding; B removes Ls and adds Cp and very large Rp in parallel with Lm. These are model alternatives, not claims about the 1608A's internal construction. Check the explicit reverse-drive note before using the forward match to discuss a capacitive mixer.

The CB-487 `interboard-audio-harness.svg` is a functional wiring map from the current parts receipt. It shows the two detachable board-to-board audio cables, the deliberately empty third contact at JR5/JM036, and the separate spring-drive path through C603. It is not a PCB layout or fit drawing. Compare connector pin names with the linked canonical receipt before wiring a sample.

The CB-488 `main-bare-solder-lands.svg` separates bare one-hole board lands from fitted connector headers and schematic-only symbols. The JM031/JM044 wire is one insulated CLEAN_OUT jumper. JM032's physical ground endpoint is intentionally unresolved. Compare the map with `main-bare-solder-lands.json` and `current-parts.csv`; do not treat it as a finished harness drawing.

The CB-489 `aux-bank-harness.svg` follows JC021’s five-pin charge/transformer set and JC022’s two-pin midpoint/negative-feed set between PowerControl and the off-board capacitor bank. The former is a sample; only the latter is in the prototype buy list. The map does not claim a mated or wired assembly. Compare it with the CB-489 connector and keyed-entry receipts, and keep the centre tap directly at the bank midpoint.

CB-442 reuses return-equalizer-parts.svg for the two-stage filter topology. Its red 91 pF label is the earlier CB-400 trial, not the capacitor values fitted in CB-442; preserve that distinction in the caption. The response plot is the engineering output `engineering/whole-amp/simulation/return-filter-redesign.svg` and must remain linked to its receipt rather than copied into the journal figure directory. The 0.5 dB screen is small-signal AC; do not describe it as a strong-signal waveform result.

The CB-443 drawing `effects-return-gain-path.svg` separates the original full-level source from two alternative lower-level source runs. Follow both through the dry/spring branches, mixer, V4 and output stage. The post-mix ×12 block is an ideal trial; the result plot is linked directly to its JSON receipt and does not establish a realizable driver or acoustic response.

CB-444 reuses the black direct-driver protection drawing and its separate result plot from the engineering simulation folder. Read common-mode pin margins separately from supply span; the report distinguishes ground faults, dual-supply loss and pin-to-pin shorts.

CB-445 pairs the black `return-winding-forward.svg` model drawing with the engineering plot `return-winding-forward.svg`. The black drawing shows only the forward-equivalent A/B models; the plot's lower panels show the separate CB-425 open-reading-conditioned pair. Preserve that distinction in both captions. The model drawing is explanatory and makes no claim about physical transformer anatomy.

CB-495’s `engineering/whole-amp/simulation/mable-single-stage-filter.svg` is an explanatory fixture drawing, checked against `engineering/whole-amp/tools/check_mable_filter_trial.py`. It shows the divider, one Sallen-Key stage, the buffered midpoint and the two bridge input coupling capacitors. Only the separate three-part passive circuit places 2.7 nF from the divider to ground. The paired plot `mable-filter-trial.svg` compares nominal Mable model responses; follow it to `mable-filter-trial.json`. Neither image is a native board schematic or physical transformer result.
