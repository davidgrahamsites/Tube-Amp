"""Ownership of unresolved quantities, physical stock and mutually exclusive choices."""

OPEN = [
    ("Tube complement", 4, "12AX7 dual triode", "heater.html", "Match each sample to the heater and cathode limits used for JJ ECC83S. Compare the Shuguang 12AX7B fit lead separately."),
    ("Output pair", 2, "EL34", "heater.html", "Specify matched operating data. Check actual heater limits, pin clearances, bias and retention. The EL34-B body study sets no electrical rating."),
    ("Speaker", 1, "Eminence Ragin Cajun, 10 inch, 8 ohm fit trial", "speaker-fit.html", "Verify the 8 ohm label, supplier and actual depth. Check the frame, impedance, phase, clearance and cabinet. Count the adapter and wiring only under Speaker hardware."),
    ("Speaker hardware", 1, "Sealed adapter, fasteners, gasket, speaker lead and plug", "speaker-fit.html", "Count the removable adapter, sealing and mounting hardware once. Verify the opening and fastener clearance. Include a dedicated pair, insulation, strain relief, keying, rated terminations and a positive load check."),
    ("HT choke", 1, "8 H with 75 ohm loss in the model", "power.html", "Specify bias current, saturation, insulation, winding heat, high-voltage rating and mount. Protect both ends."),
    ("AC cord", 1, "Local approved detachable three-wire supply cord", "harness.html", "Confirm plug, line rating, earth continuity, strain relief and guard."),
    ("Earth hardware", 1, "Dedicated protective-earth stud assembly", "index.html#earth", "Count ring lugs, locking hardware, separate bonds to exposed metal and defined signal bond. Confirm conductor sizes after fault review."),
    ("Voltage selector", 1, "120 V or 220 V selector and guard", "harness.html", "Reject unproved CA10 states. Verify actual windings, poles, fuse selection and independent inhibit. Do not energize this trial."),
    ("Fuses", 2, "Line fuse positions, 120 V and 220 V", "harness.html", "Select ratings, breaking capacity, time curve and primary fault coordination. Keep 021506.3MXP, 02153.15MXP and 0215004.MXP as samples only."),
    ("Branch protection", None, "Auxiliary and secondary protection", "power.html", "Close fault current, wire capacity, fuse curves, disconnect rating, barriers and label schedule."),
    ("Control power", 1, "Main switch and guards", "harness.html", "Specify line and neutral interruption and restart behavior. Include cover interlocks where required."),
    ("Primary cutoff", 2, "Independent disconnect paths", "power.html", "Select rated actuators, drives, suppression, release feedback, reset logic and welded-contact detection. Include their power source."),
    ("Restart sensing", 2, "Independent monitor paths", "power.html", "Account for each high-voltage divider, return, open-lead check, isolation barrier, power check and diagnostic. No check may bypass the other."),
    ("Charge", 1, "Staged HT charge, discharge and interlocks", "power.html", "Check pulse rating, delay, loss of drive, welded switch, reclosure, hot restart and stored charge."),
    ("Bias", 1, "Bias protection and supervision", "aux.html#control", "Check bias and continuity at both EL34 grid pins. Include the isolated JCE0324D24 trial. Check the outer terminals, loaded startup, reserve, loss detection, power removal and reverse voltage."),
    ("Cathode protection", 2, "Separate EL34 limiter, shunt and trip circuits", "harness.html", "Keep R110 and R111 at 1 ohm in the model. Count one 125 mA limiter, 220 uF bypass, 100k discharge path and independent detector per tube. Check the optional clamp separately. Specify pulse, voltage, tolerance, cooling and fault limits."),
    ("Screen and preamp", None, "Cutoffs, monitors, clamping and insulation", "power.html", "Check three HSA501K8J study parts and one HSA501K5J outside the fixed count. Verify screen protection, control leads, source limits, switch failure, thermal mounting and insulation."),
    ("Floating heater", 1, "Doubler and converter support network", "heater.html", "Select two warm diodes, bypass and precharge, trim and clamps. Include insulation and extra mounting space. Keep these diodes separate from D201 to D204."),
    ("Output heat", 1, "0.22 ohm ballast and controlled bypass trial", "heater.html", "Include the switch, detector and fault shutdown. Rate the assembly for hot loss. Do not credit either stuck state."),
    ("Pilot", 1, "6.3 V indicator with holder", "heater.html", "The model allows 0.15 A. Check inrush and insulation."),
    ("Thermal parts", None, "Power carriers, sinks, washers, insulation and clamps", "copper.html", "Include U4 to U7, U210, R151, R234, rectifiers and all high-loss devices. Verify mounting stress and airflow."),
    ("Controller", 1, "Supervisor carrier and control interfaces", "control.html", "Count U3 and C321 once. Add the removable interface, fail-safe returns, power checks and conditioning after final review."),
    ("Logic trip", 1, "Fast protection and reset hardware", "logic.html", "Include the complete local trip and latch path. Verify detection, leakage, filter impedance, shunt behavior, breaker limits and release."),
    ("Tap damping", 1, "External R151 and C151 support", "copper.html", "Devices counted once on Main. Add the insulated support, input pair, fasteners and thermal hardware. Keep JM037 for sensing only."),
    ("Reset", 1, "SW3 manual reset", "harness.html", "Check the actual normally open momentary switch, return and inadvertent operation."),
    ("Expression", 1, "PANEL and EXPRESSION selector", "spring.html", "Use an isolated maintained changeover. Verify sleeve sensing and the empty-jack state. Keep the footswitch separate."),
    ("Expression electronics", 1, "Reader, reference, protection and interface", "spring.html", "Check one TLV9061, one TMUX1511 and one ATtiny1616 trial. Count the 5 V reference, bypasses, harness, power checks and firmware interface. Count U632 and U633 only on Reverb."),
    ("Return power", 1, "Bridge control, local protection and carrier", "return.html", "Verify insulated outputs, damping, both mutes, local supply holds, interlocks, BD mode and direct right-input grounds. Exclude the alternative evaluation board."),
    ("Return transformer", 1, "Effective winding and load", "return.html", "Reserve the loose Mable sample for measurement. Record qualified reuse or replacement once. Leave the extra tuning capacitors open."),
    ("Socket hardware", None, "Keyed carriers, support and mating contacts", "one.html#service", "Verify device by device. Count both contact halves. Do not assume a socket exception."),
    ("Harness", None, "Wire, terminals, shields and fasteners", "harness.html", "Use the interface register. Measure installed lengths and service slack. Count ends, lead pairs, glands, boots, supports, strain relief and crimp setup scrap."),
    ("Panel and chassis", 1, "Chassis, panels, markings, guards and service access", "service.html", "Complete the wood and metal fit check. Include carriers, fasteners, tapped supports, cable ties, grommets and barriers. Keep drilling on hold."),
    ("Mounts", 14, "Support positions from the drawings", "service.html", "Verify the installed stack and tool path at each position. Do not infer fastener length or hole diameter."),
    ("Board set", 1, "Main, PowerControl and Reverb", "index.html#release", "Quote each board, assembly, stencil, tooling, test and spares separately. Include any separate carrier work. Keep all fabrication on hold."),
    ("Consumables and fixtures", None, "Assembly and home test materials", "one.html#cost", "Count solder, insulation, test adapters, rated loads, safety equipment and metrology gaps separately before approval.")
]

STOCK = [
    ("Cabinet", "1", "FB-025", "Received", "Check condition, mounting and speaker clearance."),
    ("Spring tank", "1", "FB-025", "Received", "Preserve its actual wiring and connector measurements. Verify drive and isolation."),
    ("Mable MATR0206", "1", "FB-333", "Received", "Loose transformer only. Confirm transfer, loss, phase and load before assigning installed service."),
    ("Film resistor kit", "1 kit", "FB-338", "Reported on hand", "Select two checked 100 kilohm parts for the loose test. No installed rating credit."),
    ("2.7 nF capacitor", "1", "FB-338", "Owner reports purchase", "Part and voltage rating unknown. Do not substitute for a final amplifier component."),
    ("Bench cables", "", "FB-341", "Purchase reported", "Confirm arrival and actual endpoints. Do not order a second set by default."),
    ("Rigol DG1022, Siglent SDS1062CM and GPD-3303S", "1 each", "FB-346", "Reported on hand", "Check the exact labels, accessories, calibration and ratings before each test.")
]


def pending():
    return [dict(group=k, count=n, need=q, source=link, action=a, approved=0)
            for k,n,q,link,a in OPEN]


def stock():
    return [dict(item=k, count=n, record=event, condition=state, check=test,
                 applied_to_order=0, approved=0) for k,n,event,state,test in STOCK]
