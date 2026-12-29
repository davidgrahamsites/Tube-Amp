"""Check the proposed JM905 optical LED drive, native interfaces and shared power budget."""
from itertools import product
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

from check_loaded_screen_supply import SIM, amp

AMP = SIM.parent
CONDITIONS = json.loads((AMP/'aux-supply/results/primary-coil-budget.json').read_text())
LED_R = 1690.
SHUNT_R = 10000.
BUS_BLEED = 4700.
GATE_UP = 5100.
GATE_FEED = 390.
PART_ERROR = .02
HOT_PFET = 20.      # bounded sensitivity above the 25 C maximum
HOT_NFET = .25
HARNESS_R = 2.       # both wires plus contact drops, per branch
VF_HIGH = 1.7        # hot/cold fixture allowance; 25 C data-sheet maximum is 1.5 V
LOGIC_HIGH = 5.25
DEVICES = ('U903','U904','U905')


def native_connector():
    with TemporaryDirectory() as tmp:
        export = Path(tmp)/'main.xml'
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml',
                        '-o',str(export),str(amp.BOARD)],check=True)
        tree = ET.parse(export)
    values = {part.get('ref'):part.findtext('value') for part in tree.findall('.//components/comp')}
    pins = {(node.get('ref'),node.get('pin')):net.get('name') for net in tree.findall('.//nets/net')
            for node in net.findall('node')}
    rows=[]
    for position,part in enumerate(DEVICES):
        assert values[part]==('AQV256HA' if position==0 else 'AQV414EH')
        pair=[]
        for pin in (1,2):
            jpin=2*position+pin
            net=pins[part,str(pin)]
            assert pins['JM905',str(jpin)]==net
            pair.append(dict(led_pin=pin,connector_pin=jpin,net=net))
        rows.append(dict(part=part,value=values[part],pair=pair))
    return rows


def current_and_heat():
    low,high = CONDITIONS['reed_feed_V']
    l,h = 1-PART_ERROR,1+PART_ERROR
    # Upper currents allow zero forward drop and a shorted input LED.
    branch_max = high/(LED_R*l)
    bus_max = 3*branch_max+high/(BUS_BLEED*l)
    drive_max = high/((GATE_FEED+GATE_UP)*l)
    branch_min = (low-bus_max*HOT_PFET-VF_HIGH)/(LED_R*h+HARNESS_R+HOT_NFET)
    led_min = branch_min-VF_HIGH/(SHUNT_R*l)
    load_W = high*(bus_max+drive_max)
    extra_input_W = load_W/.80
    updated = []
    for row in CONDITIONS['rows']:
        updated.append(dict(rail_V=row['rail_V'],energized=row['energized'],
              power_W=row['power_W']+extra_input_W,
              current_A=row['current_A']+extra_input_W/row['rail_V']))
    margin_W = CONDITIONS['source_budget_W']-max(x['power_W'] for x in updated)
    margin_A = CONDITIONS['source_budget_A']-max(x['current_A'] for x in updated)

    # Four driven MOSFET gates discharge via 4.7k when unpowered. Count all
    # four pull-downs, both 4.7k clear pull-ups and 0.5 mA for new logic at once.
    held_added_A = 6*LOGIC_HIGH/(4700*l)+.0005
    hold_s = 176e-6*(4.6-3.3)/(.030+held_added_A)
    min_vgs = low*GATE_UP*l/(GATE_UP*l+GATE_FEED*h+HOT_NFET)
    assert led_min>.005 and branch_max<.010 and min_vgs>10
    assert margin_W>0 and margin_A>0 and hold_s>.005
    return dict(minimum_LED_A=led_min,maximum_branch_A=branch_max,
                maximum_ballast_W=high**2/(LED_R*l),common_bus_A=bus_max,
                minimum_PFET_gate_magnitude_V=min_vgs,maximum_PFET_W=HOT_PFET*bus_max**2,
                enable_divider_A=drive_max,additional_buck_W=load_W,
                additional_source_W=extra_input_W,updated_source_rows=updated,
                remaining_RS35_W=margin_W,remaining_RS35_A=margin_A,
                buck_total_output_W=CONDITIONS['output_W']+load_W,
                held_logic_additional_A=held_added_A,computed_hold_s=hold_s,
                separate_bus_off_leakage_A=.000100,individual_off_leakage_A=.000050,
                bus_leakage_voltage_V=.0001*BUS_BLEED*h)


def commands(phases, arms, fault=None):
    # Gate A controls a shared P-channel feed. Each LED has a separate sink
    # qualified by gate B. Common and individual stuck-on cases are distinct.
    a,b=arms
    supply=a or fault in ('supply_short','arm_A_high')
    sinks=[(b or fault=='arm_B_high') and phase for phase in phases]
    if fault in DEVICES:
        sinks[DEVICES.index(fault)]=True
    return [supply and sink for sink in sinks]


def latch_sequence(events):
    # An asserted clear dominates a clock edge. A held-high rearm input has no
    # second rising edge when the fault disappears.
    q=False
    last_clock=False
    states=[]
    for clear,clock,valid in events:
        if clear:
            q=False
        elif clock and not last_clock:
            q=valid
        states.append(q)
        last_clock=clock
    return states


def main():
    faults=(None,'supply_short','arm_A_high','arm_B_high',*DEVICES)
    logic=[]
    for phases in product((False,True),repeat=3):
        assert commands(phases,(True,True))==list(phases)
        for fault in faults:
            leds=commands(phases,(False,False),fault)
            assert not any(leds)
            logic.append(dict(phase_commands=phases,stuck_on=fault,leds_after_trip=leds))
    events=[(True,True,False),(False,True,True),(False,False,True),
            (False,True,True),(True,True,True),(False,True,True),
            (False,False,False),(False,True,False),(False,False,True),(False,True,True)]
    states=latch_sequence(events)
    assert states==[False,False,False,True,False,False,False,False,False,True]
    result=dict(checkpoint='CB-322',hardware_verified=False,
                native_JM905=native_connector(),source='CB-291 LMZ14201H reed-coil output',
                feed_V=CONDITIONS['reed_feed_V'],ballast_ohm=LED_R,shunt_ohm=SHUNT_R,
                bus_bleed_ohm=BUS_BLEED,dc=current_and_heat(),trip_logic=logic,
                rearm_events_clear_clock_valid=events,rearm_results=states,
                assumptions='±2% resistors, up to 2 ohms of branch wiring, 1.7 V LED corner, 20 ohm P-channel and 0.25 ohm N-channel. 85 C circuit thermal trial. Status and timing of optical contacts require separate checks.')
    (SIM/'return-contact-drive.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
