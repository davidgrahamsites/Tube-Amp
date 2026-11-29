# Trial package definitions

Owner: Renegade prototype integration.

Inputs: The TDK B3277*M four-wire mechanical drawing and B32776M4476J000 ordering row linked in ../layout.html.

Process: Keep the library under Renegade_Trial.pretty and its relative project table under ../boards/.

Outputs: One trial KiCad footprint.

Human check: Compare the case and four leads with the exact order variant before ordering finished holes.

CB-129 adds the S102C and AQV256HA footprints. Dimensions, sources and assembly tolerances are linked in ../layout.html#cb129. The Main capture check loads both footprints through KiCad and checks their dimensions and pin numbers.

CB-134. Panasonic EEUFR1H220 uses the same D5 mm, P2 mm long-lead dimensions as the earlier EEUFR1H100. Match pad 1 to the positive lead. See ../layout.html#cb134 for the drawing and capacitance check.

CB-137. ST_STPS5H100B_DPAK follows Figure 10 of the ST datasheet. Identify the tab and unused lead before loading the board. Paste apertures are an assembly assumption.

CB-158. The GoldMax C321 trial pattern uses the manufacturer’s exact 120 pF and 680 pF drawings. The package comparison is in layout.html#cb158. Check finished holes, lead tolerance and solder fill on the prototype.

CB-162. WIMA_MKS4D052206D00KSSD is the 22 µF feedback trial. check_main_capture.py checks its native lands and catalog outline. Confirm both lead ends clear C801 before placing this part.

CB-164. The CD15 and CD19 trial footprints reserve the CDE body outlines. Check the CD15 unplated slot, finished holes, coated lead exits and the fitted component surface path before placement. See ../layout.html#cb164.

CB-167. The two Vishay bank resistor patterns follow WSL document 30100 for 0.007–0.5 Ω and CRCW-HP document 20043 for 1206 reflow. check_pending_packages.py verifies both copper patterns. Check floating-bank insulation and pulse-loop length on the populated layout.
