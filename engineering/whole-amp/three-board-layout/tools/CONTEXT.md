# Placement and verification factories

Owner: Renegade prototype integration.

Inputs: Current native source boards, the sourced film package, CB-122 driver and feed values, ../chassis.json and KiCad 10 with NumPy.

Process: Run place.py EMPTY_DIRECTORY with KiCad Python. packing.py checks projected copper and component boxes. relay_channels.py defines the two CB-122 driver cells. legends.py positions references. Run check_layout.py, check_chassis.py and draw_layout.py in order on the saved candidates. The initial placement factory does not reproduce CB-124 copper. Edit the saved native board for routing. reverb_routing.py audits the local paths and accepted residuals. Run check_reverb_spacing.py to test both voltage rules on temporary boards. Set KICAD_CLI and KICAD10_FOOTPRINT_DIR to override the macOS defaults.

Outputs: Native placements in the requested empty folder or refreshed evidence under ../review/.

Human check: Compare the three loaded boards with the package sources and inspect the placement drawing against actual assembly constraints.

CB-125 adds the recovered-port and header pin checks. check_reverb_spacing.py applies the separate 4 mm surface comparison and exercises each functional rule on disposable boards.

At CB-126 check_reverb_spacing.py tests the active three-net 4 mm surface rule with a native coupon, locates its minimum and runs the historical four-net test. Use compare_reverb_routes.py PRIOR_BOARD CURRENT_BOARD with Shapely 2 to compare copper geometry.

CB-127 uses header_fit.py inside check_chassis.py to project native JR1/JR5 pin rows and conservative plug bodies into tray coordinates. It also measures the closest pad boxes between the two horizontal boards where either net has a high-voltage rule.

CB-128. Run check_main_capture.py with KiCad Python to compare the Main XML netlist to every placed pad. Run check_pedal_loop.py to regenerate the nominal loaded jack cases with ngspice. The saved native schematic owns the circuit.

CB-130. copper_paths.py measures native pad-to-pad copper lengths for both Main and Reverb. check_chassis.py verifies the nominal board edge and proposed support reserves. Run check_pedal_headroom.py SIC_MODEL US1G_MODEL with the same hashed vendor models as the common-buffer checks.

CB-144. anode_links.py verifies the anode copper and the off-pad via. check_layout.py stores the anode checks including a scratch DRC cut control. check_power_capture.py compares all 17 rectifier schematic pins with the board.

CB-147. check_keyed_entry.py verifies both header pin maps, legends, current paths and both possible mated overhangs. check_layout.py and check_power_capture.py select checks by actual board entry. For keyed boards export_bridge_copper.py exports landed copper polygons, and check_bank_receptacle.py records both plug envelope directions.
