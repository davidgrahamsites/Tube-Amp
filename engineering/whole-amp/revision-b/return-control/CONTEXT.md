# Return control and powered-fault timing

**Owner and stage** — T05-F control study. This module owns a proposed logical test circuit and an early space estimate. No PCB, CAD or electrical release. The parent project owns the journal, handoff, supply solver, procurement and catalog.

**Inputs** — Read the previous five return-safing reports, its two feed records, the 59.600421 mA bridge allowance, published BD currents, archived carrier intent and the installed KiCad front-courtyard library. Keep source documents and the first comparison unchanged. Review manufacturer and China links in the reader before selecting exact order codes.

**Process** — study.py replays the first assessment without a powered-fault delay. drive.py, edges.py and interruption.py own analog limits. interlock.py and fault_hold.py own the reset sequences. power.py and fault_budget.py separate branch currents and preserve the first comparison. steady.py separates settled conditions from independent maxima. options.py locks the first comparison by SHA-256. package_space.py reads only the board outline and library courtyards. It uses board file XY coordinates in mm. The viewing side is the component side with +X right and +Y down. No chassis transformation is assigned.

**Circuit interface** — netmap.py owns the two-timer control section. carrier_interface.py adds the previous study and archived F interface. pin_reader.py publishes the logical connection tables. Use the separate CX27B for the extra 100 µF part. The first calculation used the local key C25 for its leakage. Retain the original F C25 at 100 nF. A net named R1 is a reset signal. R1.1 means pin 1 of resistor R1. Component pads, symbols and collision-free final references require a CAD pass.

**Outputs** — Read index.html, circuit.html, pin-table.html and limits.html. The numerical and purchase evidence is confined to evidence/. The first control option is a failed timing reference. Prefer the two independent timers for further analysis. Use +39 mA for the next supply screen. No 3 A, startup, thermal or installed-board clearance is established.

**Recheck** — Use Python 3.10 or newer. Run python3 -B study.py --check, python3 -B options.py --check, python3 -B pin_reader.py --check and python3 -B -m unittest -v test_control. Use node check_reader.mjs for an offline desktop read when needed. Rebuild only the option or pin products with the matching --write mode. The first products and listings are frozen. A fresh public catalog sample is a separate activity.

**Human check** — Trace an active FAULTZ fall from U2.3 to the S latch. Confirm S remains high through T1 and DONE. Repeat with RUN_BAD high. Verify Q1 opens independently of the timer. Check the 50 mV input limit and the startup qualifications in the reports before treating any timing result as a hardware constraint.
