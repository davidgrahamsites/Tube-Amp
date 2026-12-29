"""Distinguish the legacy dry fault from the two current board interfaces at R618."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

AMP=Path(__file__).resolve().parents[1]
SIM=AMP/'simulation'
BOARDS=AMP/'three-board-layout/boards'
KICAD='/Applications/KiCad/KiCad.app/Contents'
KIPY=KICAD+'/Frameworks/Python.framework/Versions/Current/bin/python3'
CLI=KICAD+'/MacOS/kicad-cli'
REVERB_REFS={'JR1','JR5','R601','R602','C601','R612','R618','R617','R616','C607','K3','D603','D604'}


def reverb_copper():
    import pcbnew
    board=pcbnew.LoadBoard(str(BOARDS/'Renegade_Reverb.kicad_pcb'))
    rows={}
    for footprint in board.GetFootprints():
        ref=footprint.GetReference()
        if ref in REVERB_REFS:
            rows[ref]=dict(value=footprint.GetValue(),
                pins={pad.GetNumber():pad.GetNetname() for pad in footprint.Pads() if pad.GetNumber()})
    assert set(rows)==REVERB_REFS
    return rows


def native():
    from check_filtered_return_trip import native_parts
    board=BOARDS/'Renegade_Main.kicad_sch'
    with TemporaryDirectory() as temp:
        xml=Path(temp)/'main.xml'
        subprocess.run([CLI,'sch','export','netlist','--format','kicadxml','-o',str(xml),str(board)],check=True)
        native_parts(xml)
        tree=ET.parse(xml)
    pins={(p.get('ref'),p.get('pin')):n.get('name').split('/')[-1]
          for n in tree.findall('.//nets/net') for p in n.findall('node')}
    values={e.get('ref'):e.findtext('value') for e in tree.findall('.//components/comp')}
    evidence={}
    def check(net,*terminals):
        for ref,pin in terminals:
            assert pins[ref,str(pin)]==net,(ref,pin,net)
        evidence[net]=[f'{ref}.{pin}' for ref,pin in terminals]
    check('B_EARLY',('R7',1))
    check('CL_P2',('R7',2),('C6',1))
    check('CLEAN_OUT',('C6',2),('R43',1),('R901',1),('JM031',1),('JM044',1))
    check('CLN_DIV_N1',('R901',2),('R902',1))
    check('CLN_DIV_N2',('R902',2),('R903',1))
    check('CLN_TAP',('R903',2),('R904',1),('R905',1),('C905',1))
    check('CLN_IN',('C905',2),('R906',1),('U900',3))
    check('CLN_BUF',('U900',1),('U900',2),('R912',1),('R907',1))
    check('PA_CIN_JOIN',('C920',2),('C921',1))
    check('PA_COUT_MID',('C924',2),('C925',1))
    check('PA_COUPLED_PORT',('C925',2),('R927',1),('U903',4))
    check('PA_RETURN_TO_MIX',('L921',2),('U905',4),('JM901',1))
    check('MIX_OUT',('JM036',1),('R24',1),('C19',1))
    check('PI_G1',('C19',2),('R25',1))
    check('GND',('JM036',2),('JM901',2),('R43',2),('R904',2),('R905',2),('R906',2),('R24',2))
    expected={'R7':'100k','R43':'10M','R901':'3.3M','R902':'3.3M','R903':'3.3M','R904':'221k',
              'R905':'221k','R906':'1.18M','C905':'100n','C920':'1u','C921':'1u','R24':'10M','C19':'22n','R25':'1M'}
    assert all(values[ref]==v for ref,v in expected.items())
    copper=json.loads(subprocess.check_output([KIPY,__file__,'--board-pins'],text=True))
    for ref,names in {'JR1':('PA_RETURN_TO_MIX','GND'),'JR5':('MIX_OUT','GND'),
            'R612':('PA_RETURN_TO_MIX','MIX_OUT'),'R618':('WET_AC','MIX_OUT'),
            'R617':('WET_AC','GND'),'C607':('OUT_AC','WET_AC'),'R616':('OUT_BUF','OUT_AC'),
            'C601':('PA_RETURN_TO_MIX','IN_AC'),'R601':('IN_AC','SEND_IN'),'R602':('SEND_IN','GND')}.items():
        assert all(copper[ref]['pins'][str(i)]==net for i,net in enumerate(names,1))
    assert copper['K3']['pins']['11']=='GND' and copper['K3']['pins']['13']=='WET_AC'
    for ref,val in {'R612':'100k','R618':'1M','R617':'1M','C607':'1u','C601':'100n','R601':'1.37M','R602':'100k'}.items():
        assert copper[ref]['value']==val
    return dict(main_schematic_sha256=sha256(board.read_bytes()).hexdigest(),
                reverb_board_sha256=sha256((BOARDS/'Renegade_Reverb.kicad_pcb').read_bytes()).hexdigest(),
                main_pins=evidence,main_values=expected,reverb_copper=copper)


def raw_clean(rail):
    rows=[]
    for top_count,bottom_count in ((3,2),(2,2),(3,1)):
        # All component limits directed to raise the tap numerator. The old
        # amplifier plate load is omitted, which bounds the plate fault high.
        top=top_count*3.3e6*(1-.032)
        bottom=221e3*(1+.032)/bottom_count
        raw_load=1/(1/(10e6*1.032)+1/(top+bottom))
        raw=rail*raw_load/(100e3*.968+raw_load)
        steady_tap=raw*bottom/(top+bottom)
        tap_source=1/(1/bottom+1/(top+1/(1/(100e3*.968)+1/(10e6*1.032))))
        coupled_step=steady_tap*(1.18e6*1.032)/(tap_source+1.18e6*1.032)
        rows.append(dict(upper_resistors=top_count,lower_resistors=bottom_count,raw_clean_V=raw,
                         open_circuit_tap_V=steady_tap,upper_step_into_follower_V=coupled_step,
                         intact_C905_settled_fault_increment_V=0.))
    return rows


def terminal_limits():
    # Grounded K3 or an independent opposite wet potential. This is a port
    # calculation with the phase-inverter coupling capacitor open at DC.
    results=[]
    for wet in (0.,-20.,-40.07):
        for dry in (338.03,350.,364.5523):
            rows=[]
            for e1,e2,e3 in product((-.032,.032),repeat=3):
                r1,r2,r3=100e3*(1+e1),1e6*(1+e2),10e6*(1+e3)
                mix=(dry/r1+wet/r2)/(1/r1+1/r2+1/r3)
                difference=mix-wet
                # Solve the same node for the dry terminal that places 350 V on R618.
                limit=(wet+350.)*(1+r1/r3)+350.*r1/r2
                rows.append((difference,difference**2/r2,limit))
            results.append(dict(wet_V=wet,dry_terminal_V=dry,R618_max_V=max(v[0] for v in rows),
                R618_max_W=max(v[1] for v in rows),minimum_dry_V_for_350V=min(v[2] for v in rows)))
    return results


def main():
    from check_wet_resistor_part import LEGACY, audio, mixer_model
    hardware=native()
    park=json.loads((SIM/'early-rail-start.json').read_text())
    early=park['refined_worst']['preamp']['early_peak_V']
    analysis, values=mixer_model()
    assert values['R601']==1e6
    values['R601']=1.37e6   # Checked above against the held Reverb board.
    bounds=json.loads((SIM/'wet-resistor-part.json').read_text())['resistance_bounds_ohm']
    checked=audio(analysis,values,bounds,json.loads((LEGACY/'contract.json').read_text()))
    assert all(abs(v['delta_dB'])<checked['limit_dB'] for v in checked['limiting_point_worst'].values())
    report=dict(checkpoint='CB-334',hardware_verified=False,native=hardware,
        C6_rail_trial_V=early,clean_divider=raw_clean(early),mixer_port=terminal_limits(),native_audio=checked,
        scope='The old passive C6-to-R618 path is absent from the intended buffered harness. JM031 and JM044 are '
              'raw clean landings. The dry feed is JM901.1 to JR1.1, and JR5.1 returns to JM036.1. Actual harness '
              'continuity is still a prototype check. The forced dry/wet terminal combinations do not establish which '
              'simultaneous voltages the PA/capacitors can produce. No DC gain is assigned across an intact blocking capacitor.')
    (SIM/'mixer-fault-paths.json').write_text(json.dumps(report,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    if sys.argv[1:]==['--board-pins']:
        print(json.dumps(reverb_copper()))
    else:
        main()
