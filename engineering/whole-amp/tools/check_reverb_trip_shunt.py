"""Replay the loaded tube fault with the existing normally closed spring-return relay."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

import numpy as np

from check_filtered_return_trip import fit_filter, native_parts, replace
from check_receiver_trip_backup import SIM, amp, read_model, test

REVERB = SIM.parent/'reverb-600/cad/Renegade_220V_Reverb.kicad_sch'
CONTROL = amp.BOARD.with_name('Renegade_PowerControl.kicad_sch')
TAPS = ('v(wet_ac)', 'i(vk3wet)', 'v(out_ac)')


def export(schematic, output):
    subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml',
                    '-o',str(output),str(schematic)],check=True)


def relay_nets(xml, refs):
    tree = ET.parse(xml)
    return {(item.get('ref'),int(item.get('pin'))):net.get('name')
            for net in tree.findall('.//nets/net') for item in net.findall('node')
            if item.get('ref') in refs}


def native_wet(temp):
    wet, ctl = temp/'wet.xml', temp/'ctl.xml'
    export(REVERB,wet)
    export(CONTROL,ctl)
    rel = relay_nets(wet,{'K3','R616','C607','R617','R618','D341','D603','D604'})
    assert rel['K3',6]==rel['K3',11]==rel['R617',2]=='GND'
    assert rel['K3',13]==rel['C607',2]==rel['R618',1]==rel['R617',1]==rel['D603',1]
    assert rel['C607',1]==rel['R616',2]
    assert rel['K3',1]==rel['D341',1]=='+12V' and rel['K3',16]==rel['D341',2]=='COIL_REV'
    ctl_nets = relay_nets(ctl,{'Q2','D342'})
    assert ctl_nets['Q2',1]=='REV_GATE' and ctl_nets['Q2',2]=='GND'
    assert ctl_nets['Q2',3]==ctl_nets['D342',2]=='COIL_REV' and ctl_nets['D342',1]=='+12V'
    return {f'{ref}.{pin}':name for (ref,pin),name in {**rel,**ctl_nets}.items()}


def wet_network(deck, corner, trip, state, delay, contact_ohms, bounce=False, series_ohms=100.):
    deck = fit_filter(deck,corner,trip,state)
    for element, nodes in [('R616',('OUT_BUF','OUT_AC')),('C607',('OUT_AC','WET_AC')),
                           ('R617',('WET_AC','0')),('R618',('WET_AC','MIX_OUT'))]:
        line = next(s for s in deck.splitlines() if s.startswith(element+' '))
        assert line.split()[1:3]==list(nodes), line
        if element=='R616' and series_ohms!=100.:
            assert float(line.split()[3])==100.
            deck=replace(deck,line,'R616 OUT_BUF OUT_AC '+str(series_ohms))
    # Only the final contact acts. The recovery output remains a stiff 16 V peak
    # source even after closure. No credit for K3's upstream contact or op-amp current limiting.
    when = trip+delay
    travel = [(when,0), (when+50e-6,1)]
    if bounce:
        # Two interrupted closures in the last 2 ms. "when" is the final closure.
        travel = [(when-.002,0),(when-.00195,1),(when-.0015,1),(when-.00145,0),
                  (when-.001,0),(when-.00095,1),(when-.0006,1),(when-.00055,0)]+travel
    waveform = ' '.join(f'{time:.12g} {level}' for time,level in travel)
    branch = f"""Vk3wet wet_ac wet_pin 0
Bk3wet wet_pin 0 I=V(wet_pin)*(1e-12+V(wet_gate)/{contact_ohms})
Vwetstate wet_gate 0 PWL(0 0 {waveform})
DwetA wet_z wet_ac dz27
DwetB wet_z 0 dz27
.model dz27 D(Bv=27 Ibv=5m Cjo=20p)
"""
    return replace(deck,'.end\n',branch+'.end\n')


def measurements(t, w, *, series_ohms=100.):
    current = (w['v(out_buf)']-w['v(out_ac)'])/series_ohms
    k3 = w['i(vk3wet)']
    power = series_ohms*current**2
    return dict(wet_contact_peak_A=float(max(abs(k3))),wet_contact_peak_V=float(max(abs(w['v(wet_ac)']))),
                recovery_pin_peak_A=float(max(abs(current))),R616_sampled_peak_W=float(max(power)),
                R616_energy_J=float(np.trapezoid(power,t)),
                R616_final_100ms_W=float(np.mean(power[t>t[-1]-.1])))


def run(job,models,xml,diode,*,bounce=False,series_ohms=100.):
    p,corner,trip,state,phase,delay,ohms,step = job
    case=(p,trip,100,.005,16,phase,True)
    net=partial(wet_network,corner=corner,trip=trip,state=state,delay=delay,contact_ohms=ohms,
                bounce=bounce,series_ohms=series_ohms)
    result=test(case,models,xml,diode,series_delay=.0012,receiver_works=state!='receiver_held' and state!='all_contacts_held',
                integration_step=step,terminal_network=net,terminal_vectors=TAPS,
                terminal_metrics=partial(measurements,series_ohms=series_ohms))
    if 'trace' in result:
        # The legacy series probe spans the whole inserted filter. This study
        # uses the new wet-contact probes and the cathode monitor.
        result['trace'].pop('series_contact')
        if not result['receiver_works']:
            result['trace']['receiver']['on_peak_V']=None
            result['trace']['receiver']['mixer_peak_while_shunted_V']=None
    return dict(filter_corner=corner,dry_fault=state,wet_close_delay_s=delay,wet_contact_ohm=ohms,
                step_s=step,**result)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ('sic','us1g','bav','us1m'):
        parser.add_argument(arg)
    args=parser.parse_args()
    prior=json.loads((SIM/'filtered-return-trip.json').read_text())
    controls={(r['params']['name'],r['filter_corner']):r for r in prior['detectors']}
    jobs=[]
    for (tone,c),d in controls.items():
        for state in ('series_held','receiver_held'):
            phases=(0,90,180,270) if tone=='short_1k' and c<0 else (0,)
            jobs.extend((d['params'],c,d['late_trip_s'],state,phase,.025,1.,1e-5) for phase in phases)
    d=controls['short_1k',-1]
    for state in ('receiver_held','series_held','all_contacts_held'):
        jobs.extend((d['params'],-1,d['late_trip_s'],state,0,delay,1.,1e-5) for delay in (.005,.050))
    with TemporaryDirectory() as temp,ProcessPoolExecutor(max_workers=4) as pool:
        path=Path(temp);xml=path/'main.xml'
        export(amp.BOARD,xml);native_parts(xml)
        pins=native_wet(path)
        solve=partial(run,models=(args.sic,args.us1g,args.bav),xml=str(xml),diode=read_model(args.us1m))
        rows=list(pool.map(solve,jobs))
        resolved=[r for r in rows if 'trace' in r and r['dry_fault']!='all_contacts_held']
        assert resolved
        worst=max(resolved,key=lambda r:r['trace']['max_100ms_cathode_A'])
        repeat=solve((worst['params'],worst['filter_corner'],worst['trigger_s'],worst['dry_fault'],
                      worst['wet_phase_deg'],worst['wet_close_delay_s'],worst['wet_contact_ohm'],5e-6))
    record=dict(checkpoint='CB-326',hardware_verified=False,native_pins=pins,rows=rows,refined=repeat,
        scope='Actual component connections, PA output controlled source, two passive filter corners, recovery forced to 16 V peak through native 100 ohm and 1 uF coupling. Mixer shunt failed open. Only final K3 contact closes over 50 us, on 1 ohm (10 times specified initial max). Assigned delays include installed relay dynamics.')
    (SIM/'reverb-trip-shunt.json').write_text(json.dumps(record,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
