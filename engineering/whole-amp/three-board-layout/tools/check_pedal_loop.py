"""Drive the two pedal-loop op amps from the actual KiCad XML connectivity."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

import numpy as np

MODULE = Path(__file__).resolve().parents[1]
WHOLE = MODULE.parent
sys.path.insert(0, str(WHOLE/'tools'))
import spice_runtime as sp

CLI = '/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli'
MODEL = WHOLE.parent/'solid-state-reverb/simulation/models/OPAx134.LIB'
RESISTORS = ['R100'] + [f'R{i}' for i in range(901,912)]
CAPACITORS = [f'C{i}' for i in range(901,905)]
OPAMPS = ['U900','U901']


def circuit(xml):
    tree = ET.parse(xml)
    components = {c.get('ref'):c.findtext('value') for c in tree.findall('.//components/comp')}
    pins = {(v.get('ref'),v.get('pin')):net.get('name')
            for net in tree.findall('.//nets/net') for v in net.findall('node')}
    names = {net:'n'+str(i) for i,net in enumerate(sorted(set(pins.values())))}
    names['GND'] = '0'
    def node(ref,pin):return names[pins[ref,str(pin)]]
    def endpoints(net):return sorted(f'{r}.{p}' for (r,p),n in pins.items() if n == net)
    expected = {
        'FX_SEND':['JM031.1','K2.4','R901.1'],
        'PEDAL_SEND':['J3.T','JM902.1','R906.2'],
        'PEDAL_NORMAL':['J4.TN','JM902.3','R907.2'],
        'PEDAL_RETURN':['J4.T','JM902.5','R100.1','R908.1'],
    }
    assert all(endpoints(n) == sorted(group) for n,group in expected.items()),expected
    assert pins['J3','S'] == pins['J4','S'] == pins['JM902','2'] == pins['JM902','4'] == 'GND'
    assert pins['J4','SN'].startswith('unconnected-')
    assert pins['U900','2'] == pins['U900','6'] == pins['R906','1'] == pins['R907','1']
    devices = []
    for ref in RESISTORS + CAPACITORS:
        value = components[ref].replace('M','meg')
        devices.append(f'{ref} {node(ref,1)} {node(ref,2)} {value}')
    for ref in OPAMPS:
        assert components[ref] == 'OPA134PA'
        assert all(pins[ref,p].startswith('unconnected-') for p in ('1','5','8'))
        devices.append('X'+ref+' '+' '.join(node(ref,p) for p in (3,2,7,4,6))+' OPAx134')
    return devices,names,expected


def simulate(devices,n,mode,freq,source_ohm,common_tip=False, mutual_pf=0):
    normal = mode in ('normal','send_short','return_short','high_normal_resistance')
    short = mode in ('send_short','return_plug_send_short')
    returning = mode in ('return_plug','return_plug_send_short')
    contact_ohm = 1e5 if mode=='high_normal_resistance' else .10
    split = '\n'.join(devices)
    rx,tx,norm,out = [n[s] for s in ('PEDAL_RETURN','PEDAL_SEND','PEDAL_NORMAL','FX_LV_GAIN_OUT')]
    deck = f'''Main effects jack circuit
.temp 25
.include "{MODEL}"
.options method=gear reltol=.0001
Vpos {n['+15V']} 0 15
Vneg {n['-15V']} 0 -15
Vraw source 0 DC 0 AC 1 SIN(0 135 {freq})
Rsource source {n['FX_SEND']} {source_ohm}
{split}
Rsendload {tx} 0 {0.01 if short else 10000}
Csend {tx} 0 2n
Rcontact {tx if common_tip else norm} {rx} {contact_ohm if normal else 1e12}
Creturn {rx} 0 500p
{f"Rshort_return {rx} 0 0.01" if mode=="return_short" else ""}
{f"Cmutual {norm} {rx} {mutual_pf}p" if mutual_pf else ""}
Vpedal pedal 0 DC 0 AC 0 SIN(0 1 {freq})
Rpedal pedal {rx} {100 if returning else 1e12}
Rdownstream {out} 0 283k
.end'''
    sp.load(deck)
    sp.cmd('op')
    offset = float(sp.vector('v('+out+')')[-1])
    sp.cmd(f'tran {1/(freq*200)} {12/freq} {6/freq}')
    t = np.array(sp.vector('time'))
    assert t[-1] >= 12/freq*(1-1e-6),(mode,freq,sp.logs[-8:])
    grid = np.arange(1000)*4/(freq*1000)+8/freq
    def amplitude(node):
        wave=np.interp(grid,t,sp.vector('v('+node+')'))
        return float(abs(2*np.mean(wave*np.exp(-2j*np.pi*freq*grid))))
    result=dict(mode=mode,hz=freq,source_ohm=source_ohm,common_tip_control=common_tip,
                mutual_pf=mutual_pf,send_Vpk=amplitude(tx),return_Vpk=amplitude(rx),low_gain_out_Vpk=amplitude(out),
                out_dc_V=offset)
    sp.cmd('destroy all')
    return result


def check(path):
    with tempfile.TemporaryDirectory() as d:
        xml=Path(d)/'main.xml'
        subprocess.run([CLI,'sch','export','netlist','--format','kicadxml','-o',str(xml),str(path)],check=True)
        devices,n,expected=circuit(xml)
    cases=[simulate(devices,n,mode,f,r) for mode in
           ('normal','send_short','return_plug','open_return_cable') for f in (1000,20000)
           for r in (1,100000)]
    control=simulate(devices,n,'send_short',1000,1,common_tip=True)
    for row in cases:
        if row['mode']=='normal':
            assert 6.40 < row['low_gain_out_Vpk'] < 6.60,row
        if row['mode']=='return_plug':
            assert 4.75 < row['low_gain_out_Vpk'] < 4.86,row
        if row['mode']=='open_return_cable':
            assert row['low_gain_out_Vpk'] < .001,row
        if row['mode']=='send_short':
            normal=next(v for v in cases if v['mode']=='normal' and
                        (v['hz'],v['source_ohm'])==(row['hz'],row['source_ohm']))
            row['loss_relative_to_normal_dB']=float(20*np.log10(row['low_gain_out_Vpk']/normal['low_gain_out_Vpk']))
            assert abs(row['loss_relative_to_normal_dB']) < .5 and row['send_Vpk'] < .001,row
    assert control['low_gain_out_Vpk'] < .002
    coupling=[simulate(devices,n,'open_return_cable',hz,1,mutual_pf=pf)
              for hz in (1000,20000) for pf in (1,5,20)]
    for hz in (1000,20000):
        levels=[v['low_gain_out_Vpk'] for v in coupling if v['hz']==hz]
        assert 0 < levels[0] < levels[1] < levels[2],levels
    faults=[simulate(devices,n,mode,hz,1) for mode in
            ('return_short','return_plug_send_short','high_normal_resistance') for hz in (1000,20000)]
    for row in faults:
        mode,hz=row['mode'],row['hz']
        if mode=='return_short':
            assert row['return_Vpk'] < .001 and row['low_gain_out_Vpk'] < .002,row
        if mode=='return_plug_send_short':
            assert row['send_Vpk'] < .001 and 4.75 < row['low_gain_out_Vpk'] < 4.86,row
        if mode=='high_normal_resistance':
            baseline=next(v['low_gain_out_Vpk'] for v in cases if v['mode']=='normal' and v['hz']==hz and v['source_ohm']==1)
            row['loss_relative_to_normal_dB']=float(20*np.log10(row['low_gain_out_Vpk']/baseline))
            assert row['loss_relative_to_normal_dB'] < -.5,row
    return dict(checkpoint='CB-131',panel_faults=faults,temperature_degC=25,open_cable_coupling_sensitivity=coupling,exported_terminal_membership=expected,
                model_sha256=hashlib.sha256(MODEL.read_bytes()).hexdigest(),
                scope='±15 V nominal. 135 V peak ideal source behind 1 ohm or 100 kohms. Pedal return stimulus 1 V peak behind 100 ohms. Load after low gain modeled as 283 kohms. Retained OPAx134 model. No PA, complete-amplifier, hot, unpowered or hardware qualification.',
                cases=cases, rejected_shared_tip_control=control)


if __name__=='__main__':
    schematic=Path(sys.argv[1]) if len(sys.argv)>1 else MODULE/'boards/Renegade_Main.kicad_sch'
    (MODULE/'review/pedal-loop-checks.json').write_text(json.dumps(check(schematic),indent=2)+'\n')
