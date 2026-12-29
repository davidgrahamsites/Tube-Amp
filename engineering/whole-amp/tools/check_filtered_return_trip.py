"""Close the tube-trip loop with the Main board return filter, three optical contacts and wet drive."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
import json
from math import pi
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

import numpy as np

from check_loaded_trip_actions import latest_detection
from check_receiver_trip_backup import SIM, amp, read_model, test

COILS = [('L920','MSS1210H-395KED',.0039,3.,.58e6),('L921','MSS1210H-825KED',.0082,6.33,.41e6)]
PROBES = ('i(ll920)','i(ll921)','v(filter_in)','v(filter_mid)','v(pa_out)','v(series_lead)','i(vpre)')


def native_parts(xml):
    tree=ET.parse(xml)
    parts={c.get('ref'):c for c in tree.findall('.//components/comp')}
    nodes={(j.get('ref'),j.get('pin')):n.get('name') for n in tree.findall('.//nets/net') for j in n.findall('node')}
    def pins(*contacts):
        nets={nodes[ref,str(pin)] for ref,pin in contacts}
        assert len(nets)==1,contacts
    for ref,mpn,_,_,_ in COILS:
        assert parts[ref].findtext("fields/field[@name='MPN']")==mpn
    expected={'C924':'2.2u','C925':'2.2u','C926':'470p','C927':'82p','C928':'120p','C929':'680p',
              'R927':'1M','R950':'10k','R951':'4.7','U903':'AQV256HA','U904':'AQV414EH','U905':'AQV414EH'}
    for ref,value in expected.items():
        assert parts[ref].findtext('value')==value
    pins(('C924',2),('C925',1))
    pins(('C925',2),('R927',1),('U903',4),('U904',4))
    pins(('U903',6),('C926',1),('L920',1))
    pins(('L920',2),('C927',1),('L921',1))
    pins(('L921',2),('C928',1),('C929',1),('U905',4),('JM901',1))
    return expected


def replace(deck,old,new):
    assert deck.count(old)==1,old
    return deck.replace(old,new)


def fit_filter(deck, corner, event, state):
    # Apply independent-contact faults on the output side. An energized LED
    # opens a Form B shunt but closes the Form A series contact.
    full_bank=2724*(1+.02*corner)
    bleed=1e6 if corner<0 else 680000*1.02
    network=f'''Bpa_bias pa_out 0 V=160+V(pa_lin)
Rfull_bank pa_out pa_cap {full_bank}
Ccoupling pa_cap series_lead {1.1e-6*(1+.1*corner)}
Rport series_lead 0 {bleed}
Rport_sense series_lead port_ref 1meg
Vport_ref port_ref 0 2.5
Cinput_filter filter_in 0 {470e-12*(1+.01*corner)}
Cmiddle_filter filter_mid 0 {82e-12*(1+.01*corner)}
Clocal_filter fx_return 0 {120e-12*(1+.05*corner)}
Creceiver_filter fx_return 0 {680e-12*(1+.01*corner)}
Charness_filter fx_return 0 {500e-12 if corner>0 else 30e-12}
'''
    for (ref,_,inductance,dcr,srf),(node,out) in zip(COILS,(('filter_in','filter_mid'),('filter_mid','fx_return'))):
        cap=(1+.20*corner)/(inductance*(2*pi*srf)**2)
        network+=f'R{ref} {node} wire_{ref} {dcr*(1+.00393*60)}\n'
        network+=f'L{ref} wire_{ref} {out} {inductance*(1+.1*corner)}\nCw{ref} {node} {out} {cap}\n'
    close=event+.005
    pre='0' if state=='all_contacts_held' else f'PWL(0 0 {close} 0 {close+.00005} 1)'
    network+=f'''Vpre series_lead pre_pin 0
Bpre pre_pin pre_r I=V(pre_pin,pre_r)*V(pre_gate)/100+(1-V(pre_gate))*10u*tanh(V(pre_pin,pre_r)/.2)
R950 pre_r 0 10.5k
Vpre_cmd pre_gate 0 {pre}
'''
    deck=replace(deck,'Cblock_pa pa_lin pa_ac 1.1u\nRout_pa pa_ac series_lead 2694\nRbleed_pa fx_return 0 1meg\n',network)
    # Retain the 1 Mohm receiver load. The port resistor and its 2.5 V monitor
    # are now upstream of the switch, as on the separately studied PA port.
    deck=replace(deck,'Bu903_gate series_in fx_return','Bu903_gate series_in filter_in')
    deck=replace(deck,'V(series_in,fx_return)/30','V(series_in,filter_in)/30')
    deck=replace(deck,'tanh(V(series_in,fx_return)/.2)','tanh(V(series_in,filter_in)/.2)')
    deck=replace(deck,'Cu903_off series_in fx_return','Cu903_off series_in filter_in')
    deck=replace(deck,'V(rx_switch,r951)*(1e-11+V(rx_gate)/100)',
                 'V(rx_switch,r951)*V(rx_gate)/100+(1-V(rx_gate))*10u*tanh(V(rx_switch,r951)/.2)')
    if state in ('series_held','all_contacts_held'):
        line=next(q for q in deck.splitlines() if q.startswith('Vu903_open '))
        deck=replace(deck,line,'Vu903_open series_open 0 0')
    return deck


def filter_metrics(t,w):
    series=w['v(series_in)']-w['v(filter_in)']
    return dict(filter=dict(winding_peak_A=[float(np.max(abs(w[x]))) for x in PROBES[:2]],
        series_peak_V=float(np.max(abs(series))),pre_shunt_peak_A=float(np.max(abs(w['i(vpre)']))),
        pa_terminal_range_V=[float(np.min(w['v(pa_out)'])),float(np.max(w['v(pa_out)']))]))


def run(job,models,xml,diode):
    params,corner,state,phase,event=job
    quiet=state=='detector'
    at=2. if quiet else event
    receiver=state not in ('receiver_held','all_contacts_held')
    primary=not quiet and state!='primary_held'
    case=(params,at,100,.005,0 if quiet else 16,phase,primary)
    failures=[]
    for step in (1e-5,5e-6,2.5e-6):
        result=test(case,models,xml,diode,series_delay=.0012,receiver_works=receiver,integration_step=step,
                    terminal_network=partial(fit_filter,corner=corner,event=at,state=state),
                    terminal_vectors=PROBES,terminal_metrics=filter_metrics,duration=.82 if quiet else None)
        if 'trace' in result:
            # The original fixture measured up to the receiver. Use the actual
            # right-hand terminal of U903 after inserting the two filter coils.
            result['trace']['series_contact']['peak_V']=result['trace']['filter']['series_peak_V']
            if quiet or state in ('series_held','all_contacts_held'):
                result['trace']['series_contact']['opens_at_s']=None
            if not receiver:
                result['trace']['receiver']['on_peak_V']=None
                result['trace']['receiver']['mixer_peak_while_shunted_V']=None
            break
        failures.append(dict(step_s=step,error=result['unresolved']))
    result.update(filter_corner=corner,state=state,prior_attempts=failures,step_s=step)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ('sic','us1g','bav','us1m'):
        parser.add_argument(arg)
    args=parser.parse_args()
    prior=json.loads((SIM/'loaded-trip-actions.json').read_text())['actuated']
    sources=[x['params'] for x in prior if x['params']['name'] in ('short_1k','short_low_E')
             and not x['disable_mute'] and not x['disable_primary']]
    with TemporaryDirectory() as temp,ProcessPoolExecutor(max_workers=4) as pool:
        xml=str(Path(temp)/'main.xml')
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(amp.BOARD)],check=True)
        parts=native_parts(xml)
        solve=partial(run,models=(args.sic,args.us1g,args.bav),xml=xml,diode=read_model(args.us1m))
        detectors=list(pool.map(solve,[(p,c,'detector',0,None) for p in sources for c in (-1,1)]))
        jobs=[]
        for row in detectors:
            if 'trace' not in row:
                continue
            when=latest_detection(row['trace'],True)
            assert when is not None
            row['late_trip_s']=when
            p=row['params'];c=row['filter_corner']
            trials=[('working',phase) for phase in (0,90,180,270)] if c>0 else [('working',0)]
            trials.extend([(name,0) for name in ('receiver_held','series_held','all_contacts_held','primary_held')])
            jobs.extend((p,c,state,phase,when) for state,phase in trials)
        actions=list(pool.map(solve,jobs))
    record=dict(checkpoint='CB-324',hardware_verified=False,native_parts=parts,detectors=detectors,actions=actions,
        scope='PA terminal controlled source, actual native passive filter values, winding DCR and resonance sensitivity, both normally-closed shunts, 1 µA / 10 µA relay leakage envelopes and 16 V wet fault drive. Six tube stages. Contacts use 1.2/5 ms trip-to-action sensitivities.')
    (SIM/'filtered-return-trip.json').write_text(json.dumps(record,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
