# Placement and verification factories

Owner: Renegade prototype integration.

Inputs: Current native source boards, the sourced film package, CB-122 driver and feed values, ../chassis.json and KiCad 10 with NumPy.

Process: Run place.py EMPTY_DIRECTORY with KiCad Python. packing.py checks projected copper and component boxes. relay_channels.py defines the two CB-122 driver cells. legends.py positions references. Run check_layout.py, check_chassis.py and draw_layout.py in order on the saved candidates. Set KICAD_CLI and KICAD10_FOOTPRINT_DIR to override the macOS defaults.

Outputs: Native placements in the requested empty folder or refreshed evidence under ../review/.

Human check: Compare the three loaded boards with the package sources and inspect the placement drawing against actual assembly constraints.
