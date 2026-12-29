"""Keep the 35 unresolved kit categories separate from parts with listed order codes."""
from base import BASE
from catalog import read
# A related drawing can cover a portion of a group. A link never asserts equivalence.
TASKS={
 'Tube complement':('V12','Check the actual preamp tube and shield. Confirm the ST-2 socket centers.'),
 'Output pair':('V56 CLIP','Confirm the selected pair, spring force, removal path and operating limits.'),
 'Speaker':('SPK RC96 RC109 JET','Confirm one driver, mounting plane, pattern, impedance and clearance.'),
 'Speaker hardware':('SPK','Measure the adapter, fasteners, seal, travel and lead exits separately.'),
 'HT choke':('L1','Verify current, voltage, insulation, mounting and winding heat for the candidate.'),
 'AC cord':('IEC','The inlet has a model. Select and check the complete cord and its plug.'),
 'Earth hardware':('','Confirm the dedicated stud, terminals, fasteners and bonding paths.'),
 'Voltage selector':('CA10','Measure the handle, terminal access and guard. The fault study remains open.'),
 'Fuses':('FUL F215','Verify each line fuse, holder, cap and protection duty. F215 shows the cartridge family.'),
 'Branch protection':('F215 IRM','Choose the holders, branch fuses and barriers. Check removal room at both pilots.'),
 'Control power':('IEC LRS','Select the main switch and guard. Check both interrupted conductors and restart behavior.'),
 'Primary cutoff':('LP1K','Check the exact contactors, drives, feedback, release detection and suppression.'),
 'Restart sensing':('','Finish the independent sensing and fault detection parts list.'),
 'Charge':('KCH TR100','Check three relays and five resistor housings. Specify the remaining mounts and controls.'),
 'Bias':('','Specify the isolated source, monitor paths and actual fittings.'),
 'Cathode protection':('V56','Specify the separate limiters, switches and sensing parts for both output tubes.'),
 'Screen and preamp':('HSA','Verify the plate, insulators, contact pressure, cooling and terminal clearances.'),
 'Floating heater':('HD CONV','Verify the converter option, diode supports, precharge and trim parts.'),
 'Output heat':('','Identify the ballast, switch, bypass drive and support.'),
 'Pilot':('','Identify the 6.3 V front lamp and holder. The IRM supplies serve different circuits.'),
 'Thermal parts':('TR100 R234','Confirm the heat sinks, insulators and fasteners. Check U210 separately.'),
 'Controller':('','Select the removable carrier and verify conditioning and return paths.'),
 'Logic trip':('IRM MGJ','Complete the trip, driver and reset hardware. The MGJ is an example.'),
 'Tap damping':('C151 TR100','Verify the mounting, insulation and duty at R151 and C151.'),
 'Reset':('','Specify SW3 separately from SW1 and SW2.'),
 'Expression':('EXP','Confirm the jack, pedal, cable and panel support.'),
 'Expression electronics':('EXP','Specify the separate circuit and support. The jack model covers only the jack.'),
 'Return power':('return-C148','Keep T05-K separate until its power, isolation and interfaces are verified.'),
 'Return transformer':('MATR0206 FX','Measure the transformer body, bracket, feet and tabs. Both views refer to one part.'),
 'Socket hardware':('V12 V56 CLIP main-U900 power-U1','Verify each contact, key, saddle and support.'),
 'Harness':('PH3 SPH','Check the proposed sections, housings, keys and actual wire lengths. No cut list.'),
 'Panel and chassis':('panel-RV1 KNOB','Check shafts, labels, metal and wood clearances, fasteners and the panel edge guide.'),
 'Mounts':('','Confirm all support stacks and tool paths. Do not select screws by hole count.'),
 'Board set':('main-C150 power-J1112 reverb-R605','Compare the source positions with P1. No board has fabrication approval.'),
 'Consumables and fixtures':('','Define the assembly tools and test fixtures separately from the installed parts.')}
def groups():
    queue=read('fit',BASE.parents[1]/'mechanical/compact/evidence')['unselected']
    assert {x['name']for x in queue['items']}==set(TASKS)
    assert len(queue['items'])==len(TASKS)==queue['count']==35
    return [(x['name'],*TASKS[x['name']])for x in queue['items']]
