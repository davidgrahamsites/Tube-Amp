# Small audio capacitors

Owner: component selection. This module checks P006, P019 and P034 against the active electric Main schematic, its board and the published hot amplifier model.

Inputs: the active Main board and sheets 01, 03, 05 and 07, the earlier Main netlist, candidate and coverage records, and the instrument-power-transfer and hot-rated-protection-nominal-high simulation receipts. Manufacturer drawings and dated mainland listings are recorded in sourcing.json.

Process: check_audio.py rebuilds the published 8 Ω fixture through the existing whole-amp adapters. It checks the fixture hash, selects each channel, sets a 1 kHz input near 25 W and measures pin 1 minus pin 2 at two time steps. Run with the same four model files as the instrument power transfer check, in SiC, US1G, BAV199 and US1M order.

    python3 check_audio.py audio-voltage.json --models SIC_MODEL US1G_MODEL BAV199_MODEL US1M_MODEL

Outputs: review.html is the reader, audio-voltage.json carries the measured simulation voltages, and sourcing.json contains board, package, price and stock observations. The central coverage register owns part selection.

Human check: compare the pads, lead pitch, lead style, dielectric and voltage on the exact ordering drawing. Confirm the part fits the available height and body outline. On the prototype, check temperature and voltage between the two capacitor leads at startup, with signal and through shutdown.

CB-502. Run check_straight_leads.py with KiCad Python to reproduce straight-lead-land.json. It checks a proposed round pad at C9 and C15 against the existing copper without changing the board. Compare the KEMET part, the physical joint and final C2 and harness clearances before releasing any footprint. The [illustrated review](cb466-fit.html#cb502) links to the sample order.
