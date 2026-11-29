"""Drive the pedal-loop op amps from the actual KiCad XML connectivity."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

import numpy as np

import main_selector

MODULE = Path(__file__).resolve().parents[1]
WHOLE = MODULE.parent
sys.path.insert(0, str(WHOLE/'tools'))
import spice_runtime as sp

CLI = '/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli'
MODEL = WHOLE.parent/'solid-state-reverb/simulation/models/OPAx134.LIB'
RECEIVER = ['R100'] + [f'R{i}' for i in range(908,912)] + ['C903','C904']
SINGLE = ('U901','OPA134PA',[(3,2,7,4,6)],('1','5','8'))
OPEN_CONTACT_PF = 5


def single_divider(pins):
    """CB-131. One divider and follower after the relay common."""
    assert pins['U900','2'] == pins['U900','6'] == pins['R906','1'] == pins['R907','1']
    return dict(checkpoint='CB-131', topology='single divider and follower after the K2 common',
                expected={'FX_SEND':['JM031.1','K2.4','R901.1'], 'PEDAL_SEND':['J3.T','JM902.1','R906.2'],
                          'PEDAL_NORMAL':['J4.TN','JM902.3','R907.2']},
                passives=[f'R{i}' for i in range(901,908)]+['C901','C902'], sources={'send':'FX_SEND'},
                amplifiers=[('U900','OPA134PA',[(3,2,7,4,6)],('1','5','8')),SINGLE], contacts={}, below_window={},
                stimulus='135 V peak ideal source behind 1 ohm or 100 kohms at the relay common.')


def buffered_selector(pins):
    """CB-133. Each channel has its own divider and follower. K2 selects both jack feeds."""
    assert {pin:pins['K2',pin] for pin in main_selector.relay_pins()} == main_selector.relay_pins()
    units = [(plus,minus,8,4,out) for plus,minus,out in (c['follower'] for c in main_selector.CHANNELS.values())]
    contacts = {channel:[(main_selector.throw_net(pole,other),main_selector.BUS[pole],other==channel)
                         for pole in main_selector.POLES for other in main_selector.CHANNELS]
                for channel in main_selector.CHANNELS}
    owned = [ref for ref in main_selector.parts() if ref[0] in 'RC']
    return dict(checkpoint='CB-133', topology='two dividers and followers before the two K2 poles',
                expected=main_selector.membership(), passives=['R43',*owned],
                sources={name:c['raw'] for name,c in main_selector.CHANNELS.items()},
                amplifiers=[(main_selector.BUFFER,'OPA2134PA',units,()),SINGLE], contacts=contacts,
                # Declared failures of the 6.40 to 6.60 V window, as (channel, Hz, source ohms). The check fails
                # when the set of failing cases differs from this list in either direction.
                below_window={**{('clean',hz,100000):'R43 10M and the 10.01M divider both load the clean raw node.'
                                 for hz in (1000,20000)},
                              ('dirty',20000,100000):'The 1M bias resistor loads the 110.5k tap. The level is 0.6 percent '
                                                     'under the CB-131 divider and falls 2 mV below the window.'},
                stimulus=f'135 V peak ideal source behind 1 ohm or 100 kohms at the driven raw channel node. '
                         f'The other raw node sits at 0 V behind the same resistance. K2 is .05 ohm closed and '
                         f'{OPEN_CONTACT_PF} pF open. R43 loads the clean node.')


def circuit(xml):
    """Name the send circuit that the netlist holds and return its devices. An unknown circuit is an error."""
    tree = ET.parse(xml)
    components = {c.get('ref'):c.findtext('value') for c in tree.findall('.//components/comp')}
    pins = {(v.get('ref'),v.get('pin')):net.get('name')
            for net in tree.findall('.//nets/net') for v in net.findall('node')}
    nets = set(pins.values())
    found = [build for marker,build in (('FX_SEND',single_divider),('SEL_SEND_CLEAN',buffered_selector)) if marker in nets]
    assert len(found) == 1, 'The netlist is neither the CB-131 single divider nor the CB-133 buffered selector.'
    c = found[0](pins)
    if c['contacts']:
        bias = {components[channel['bias']] for channel in main_selector.CHANNELS.values()}
        assert len(bias) == 1 and bias <= {'1M', '1.18M'}, bias
        if bias == {'1.18M'}:
            c.update(checkpoint='CB-152', below_window={})
    names = {net:'n'+str(i) for i,net in enumerate(sorted(nets))}
    names['GND'] = '0'
    def node(ref,pin):return names[pins[ref,str(pin)]]
    def endpoints(net):return sorted(f'{r}.{p}' for (r,p),n in pins.items() if n == net)
    c['expected']['PEDAL_RETURN'] = ['J4.T','JM902.5','R100.1','R908.1']
    assert all(endpoints(n) == sorted(group) for n,group in c['expected'].items()),c['expected']
    assert pins['J3','S'] == pins['J4','S'] == pins['JM902','2'] == pins['JM902','4'] == 'GND'
    assert pins['J4','SN'].startswith('unconnected-')
    devices = []
    for ref in sorted(set(c.pop('passives')+RECEIVER)):
        value = components[ref].replace('M','meg')
        devices.append(f'{ref} {node(ref,1)} {node(ref,2)} {value}')
    for ref,part,units,unused in c.pop('amplifiers'):
        assert components[ref] == part,(ref,components[ref])
        assert all(pins[ref,p].startswith('unconnected-') for p in unused)
        for i,unit in enumerate(units):
            devices.append(f'X{ref}_{i} '+' '.join(node(ref,p) for p in unit)+' OPAx134')
    return dict(c,devices=devices,names=names)


def simulate(c,channel,mode,freq,source_ohm,common_tip=False,mutual_pf=0,driven=None,*,temperature=25):
    """channel is the selected source. driven carries the signal and defaults to the selected source."""
    normal = mode in ('normal','send_short','return_short','high_normal_resistance')
    short = mode in ('send_short','return_plug_send_short')
    returning = mode in ('return_plug','return_plug_send_short')
    contact_ohm = 1e5 if mode=='high_normal_resistance' else .10
    n = c['names']
    driven = driven or channel
    split = '\n'.join(c['devices'])
    feeds = '\n'.join(f'V{key} raw_{key} 0 DC 0 AC {int(key==driven)} SIN(0 {135 if key==driven else 0} {freq})\n'
                      f'Rsource_{key} raw_{key} {n[net]} {source_ohm}' for key,net in c['sources'].items())
    relay = '\n'.join(f'Rk{i} {n[throw]} {n[bus]} {".05" if closed else "1e12"}\nCk{i} {n[throw]} {n[bus]} {OPEN_CONTACT_PF}p'
                      for i,(throw,bus,closed) in enumerate(c['contacts'].get(channel,[])))
    rx,tx,norm,out = [n[s] for s in ('PEDAL_RETURN','PEDAL_SEND','PEDAL_NORMAL','FX_LV_GAIN_OUT')]
    deck = f'''Main effects jack circuit
.temp {temperature}
.include "{MODEL}"
.options method=gear reltol=.0001
Vpos {n['+15V']} 0 15
Vneg {n['-15V']} 0 -15
{feeds}
{relay}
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
    result=dict(channel=channel,driven=driven,mode=mode,hz=freq,source_ohm=source_ohm,common_tip_control=common_tip,
                mutual_pf=mutual_pf,send_Vpk=amplitude(tx),return_Vpk=amplitude(rx),low_gain_out_Vpk=amplitude(out),
                out_dc_V=offset)
    sp.cmd('destroy all')
    return result


def check(path):
    with tempfile.TemporaryDirectory() as d:
        xml=Path(d)/'main.xml'
        subprocess.run([CLI,'sch','export','netlist','--format','kicadxml','-o',str(xml),str(path)],check=True)
        c=circuit(xml)
    channels=list(c['sources'])
    cases,controls,coupling,faults,unselected=[],[],[],[],[]
    for channel in channels:
        rows=[simulate(c,channel,mode,f,r) for mode in
              ('normal','send_short','return_plug','open_return_cable') for f in (1000,20000)
              for r in (1,100000)]
        control=simulate(c,channel,'send_short',1000,1,common_tip=True)
        for row in rows:
            if row['mode']=='normal':
                row['inside_6.40_to_6.60_V']=6.40 < row['low_gain_out_Vpk'] < 6.60
                assert row['low_gain_out_Vpk'] < 6.60 and row['inside_6.40_to_6.60_V']==((channel,row['hz'],row['source_ohm']) not in c['below_window']),row
            if row['mode']=='return_plug':
                assert 4.75 < row['low_gain_out_Vpk'] < 4.86,row
            if row['mode']=='open_return_cable':
                assert row['low_gain_out_Vpk'] < .001,row
            if row['mode']=='send_short':
                normal=next(v for v in rows if v['mode']=='normal' and
                            (v['hz'],v['source_ohm'])==(row['hz'],row['source_ohm']))
                row['loss_relative_to_normal_dB']=float(20*np.log10(row['low_gain_out_Vpk']/normal['low_gain_out_Vpk']))
                assert abs(row['loss_relative_to_normal_dB']) < .5 and row['send_Vpk'] < .001,row
        assert control['low_gain_out_Vpk'] < .002
        coupled=[simulate(c,channel,'open_return_cable',hz,1,mutual_pf=pf)
                 for hz in (1000,20000) for pf in (1,5,20)]
        for hz in (1000,20000):
            levels=[v['low_gain_out_Vpk'] for v in coupled if v['hz']==hz]
            assert 0 < levels[0] < levels[1] < levels[2],levels
        failed=[simulate(c,channel,mode,hz,1) for mode in
                ('return_short','return_plug_send_short','high_normal_resistance') for hz in (1000,20000)]
        for row in failed:
            mode,hz=row['mode'],row['hz']
            if mode=='return_short':
                assert row['return_Vpk'] < .001 and row['low_gain_out_Vpk'] < .002,row
            if mode=='return_plug_send_short':
                assert row['send_Vpk'] < .001 and 4.75 < row['low_gain_out_Vpk'] < 4.86,row
            if mode=='high_normal_resistance':
                baseline=next(v['low_gain_out_Vpk'] for v in rows if v['mode']=='normal' and v['hz']==hz and v['source_ohm']==1)
                row['loss_relative_to_normal_dB']=float(20*np.log10(row['low_gain_out_Vpk']/baseline))
                assert row['loss_relative_to_normal_dB'] < -.5,row
        # With two channels, drive the one that K2 has released and listen on the selected path.
        for other in channels:
            if other==channel: continue
            for hz in (1000,20000):
                row=simulate(c,channel,'normal',hz,1,driven=other)
                wanted=next(v['low_gain_out_Vpk'] for v in rows if v['mode']=='normal' and v['hz']==hz and v['source_ohm']==1)
                row['relative_to_selected_dB']=float(20*np.log10(row['low_gain_out_Vpk']/wanted))
                assert row['relative_to_selected_dB'] < -60,row
                unselected.append(row)
        cases+=rows;controls.append(control);coupling+=coupled;faults+=failed
    result=dict(checkpoint=c['checkpoint'],topology=c['topology'],panel_faults=faults,temperature_degC=25,
                open_cable_coupling_sensitivity=coupling,exported_terminal_membership=c['expected'],
                model_sha256=hashlib.sha256(MODEL.read_bytes()).hexdigest(),
                scope='±15 V nominal. '+c['stimulus']+' Pedal return stimulus 1 V peak behind 100 ohms. Load after low gain modeled as 283 kohms. Retained OPAx134 model. No PA, complete-amplifier, hot, unpowered or hardware qualification.',
                cases=cases, rejected_shared_tip_control=controls[0] if len(controls)==1 else controls,
                normal_level_window_met=not c['below_window'],
                normal_level_failures=[dict(channel=ch,hz=hz,source_ohm=ohm,reason=why) for (ch,hz,ohm),why in c['below_window'].items()])
    if c['contacts']:
        # The CB-133 simulation fixture and the native relay must use one contact map.
        from check_buffered_selector import POLES
        assert POLES == main_selector.POLES,(POLES,main_selector.POLES)
        result.update(contact_map=POLES,open_contact_pF=OPEN_CONTACT_PF,unselected_channel_driven=unselected)
    return result


if __name__=='__main__':
    # A schematic other than the active one needs its own receipt path. It never replaces the active receipt.
    assert len(sys.argv) in (1,3),'usage: check_pedal_loop.py [SCHEMATIC RECEIPT]'
    schematic,receipt=map(Path,sys.argv[1:]) if len(sys.argv)==3 else (MODULE/'boards/Renegade_Main.kicad_sch',MODULE/'review/pedal-loop-checks.json')
    receipt.write_text(json.dumps(check(schematic),indent=2)+'\n')
