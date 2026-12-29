"""Checks that need off-drawing parts or an actual assembled amplifier."""
from cards import item

# Each released build needs its own test plan, fixtures, limits and evidence.
STAGES=[
('Release','Build identity','index.html','Identify the serial number, owner, qualified reviewer and released revisions. Reconcile the board, harness, mechanical, parts and deviation records.'),
('Release','Work control','inspection.html#hold','Confirm complete disconnection, control of reconnection and a verified absence of hazardous voltage. Include independent supplies and stored energy.'),
('Release','Equipment','inspection.html#hold','Have the reviewer approve the instruments, sources, ranges, condition, calibration, uncertainty and numerical limits for this exact configuration.'),
('Receive','Substitutions','one.html','Record the manufacturer, order number, lot, quantity, packaging, physical marks and damage. Resolve every unapproved substitution before installation.'),
('Receive','First fit','parts.html','Match each body, pin order, pin cross section, shoulder, pitch, standoff, hole and slot. Include insulation sleeves, tabs and terminal access.'),
('Receive','Wire samples','harness.html','Record the contact, wire size and strand count, insulation, tool and die. Check strip, crimp, pull and resistance on representative samples for each combination.'),
('Receive','Screw samples','harness.html','Check the selected wire preparation, individual strip length, torque range, retention and torque tool calibration for each clamp type.'),
('Fit','Chassis','cabinet.html','Try the actual shell, driver, tank, trays, lip, adapter, controls, transformer cases and metal covers together. Record the tightest dimensions.'),
('Fit','Supports','service.html','Check each support and fastener, head, washer, thread engagement, torque, entry path, wrench clearance and withdrawal. Keep chips and cuttings out.'),
('Fit','Controls','controls.html','Check stops, direction, knob clearance, shaft reach, faceplate thickness and insulation. Record the actual lug view before attaching leads.'),
('Fit','Socket access','service.html','Verify retention, socket keys, heater wiring and individual tube withdrawal with all neighboring parts, leads and covers accounted for.'),
('Fit','Thermal hardware','copper.html','Verify heat paths, insulating pads, washers, contact area and terminal spacing. Check live tabs against accessible metal. Keep the damping pair out of the sense leads.'),
('Fit','Retention','cabinet.html','Record supports for heavy parts, strain relief, edge protection and cable bends. Check that panel removal cannot pull the safety bond or damage insulation.'),
('Electrical','Inlet','harness.html','Reconcile line, neutral and protective earth, inlet terminals, actual cord, strain relief, cap access, branch disconnect and separate control supply.'),
('Electrical','Fuses','one.html','Match each fitted fuse to the approved line mode or branch. Verify the current, voltage, breaking capacity, time characteristic, holder and label.'),
('Electrical','120 V mode','harness.html','Compare the isolated selector contact schedule, interlocks, guarded marking and primary connections with the approved 120 V, 60 Hz drawing.'),
('Electrical','220 V mode','harness.html','Repeat independently for the approved 220 V, 50 Hz drawing. Verify every unused primary lead is separately insulated.'),
('Electrical','Selector faults','harness.html','Review intermediate, reversed, bridged and inconsistent contact states on an isolated fixture or drawing. Block mains connection until the winding phase and both protections are proven.'),
('Electrical','Residual energy','power.html','Identify every storage island, discharge path and protected test point, including separated bias, heater, high-voltage and auxiliary branches. Verify the unpowered component paths.'),
('Electrical','Return paths','index.html#earth','Trace the protective path first. Verify the separate common bond, NT630 and floating bridge boundaries. Check independent heater references.'),
('Electrical','Insulation','rules.html','Check the approved barriers, winding classes, actual air and surface distances, terminal accessibility, lead dress and fastener movement. Review the test boundary before any insulation test.'),
('Electrical','Local power','power.html','Check transformer identities, polarity markings, rectifier and electrolytic orientation, heat sinks, bleeders, rail polarity, the local 400 ohm load and the negative grid feed to both sockets.'),
('Electrical','Cutoff and restart','logic.html','Trace bias sensing, heaters, breaker, primary cutoff, restart inhibit, muted defaults and each independent supply. Do not infer their timing from continuity.'),
('Electrical','Audio and jacks','harness.html','Check the input return, send, return, normal contacts and both pedal jacks in every intended static state. Keep the expression and footswitch functions separate.'),
('Electrical','Output path','harness.html','Match S3 and J5 to the actual transformer drawing. Inspect the fixed 4 ohm sense pair, damping branch, selected load, return and speaker frame isolation.'),
('Electrical','Spring and expression','spring.html','Match the two tank ends and screen paths. Confirm JR6, JR7, the separate RV602 lead and physical disconnect contacts. Record each actual controller connection.'),
('Electrical','Return carrier','return.html','Identify the single-stage circuit and screened parts. Reconcile the separate bridge module and loose winding record. Check both driven legs and both mute receivers.'),
('Close','Clean and inspect','drawings.html','Inspect polarity, keys, solder, mechanical damage, clipped leads, contamination and foreign objects under magnification. Recheck after rework.'),
('Close','Final routing','service.html','Repeat the insulation and bond checks after installing all hardware. Verify heat, vibration, cable movement, removal order, service labels and guard access.'),
('Close','Independent review','inspection.html#record','Record the actual drawing changes, defects, disposition, repair and retest evidence. Require independent review of the physical assembly before considering commissioning.'),
]


def cards():
    for mode,part,source,method in STAGES:
        yield item('Assembly',part,mode,method,'../'+source)
