# Trial package definitions

Owner: Renegade prototype integration.

Inputs: The TDK B3277*M four-wire mechanical drawing and B32776M4476J000 ordering row linked in ../layout.html.

Process: Keep the library under Renegade_Trial.pretty and its relative project table under ../boards/.

Outputs: One trial KiCad footprint.

Human check: Compare the case and four leads with the exact order variant before ordering finished holes.

CB-129 adds the S102C and AQV256HA footprints. Dimensions, sources and assembly tolerances are linked in ../layout.html#cb129. The Main capture check loads both footprints through KiCad and checks their dimensions and pin numbers.
