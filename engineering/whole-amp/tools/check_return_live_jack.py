"""Measure live, full-level insertion and removal at the existing J4 contact interface."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import json
from pathlib import Path
import numpy as np

from check_return_bridge_waveform import SIM, sp, change
from check_return_jack_transfer import jack_deck, contact_control, OPEN_US, MAKE_US
from check_return_playing_matrix import digest, store
from return_pedal_reference import checked_models,fixture_hash

HZ=1000.
PERIOD_US=1e6/HZ
PHASES={'rising_zero':0.,'positive_crest':.25,'falling_zero':.5,'negative_crest':.75}
STEPS=(4.,2.)
AUDIO=('fx_return','pi_g1','speaker')
DC_MV=10
AMP_V=1.35


def fixture(models,direction,phase,resolve_contact=False):
    deck=jack_deck(models,DC_MV,True)
    at=(30+PHASES[phase])*PERIOD_US
    start_normal=int(direction=='insert')
    start_plug=1-start_normal
    normal_at=at-500 if direction=='insert' else at+500
    plug_at=at
    # Contact commands take 1 us. The chosen sine phase is at the start
    # of the plug command; sample the actual cable voltage at that instant.
    for pin,original,when,initial in [('nctl416',OPEN_US,normal_at,start_normal),
                                      ('pctl416',MAKE_US,plug_at,start_plug)]:
        default=int(pin=='nctl416')
        after=initial if direction=='continuous' else 1-initial
        control=contact_control(pin,when,initial,after)
        if resolve_contact and initial!=after:
            knots=' '.join(f'{when+d:.9f}u {initial+(after-initial)*d:.9f}' for d in (.549,.55,.551))
            control=control.replace(f'{when+1}u',f'{knots} {when+1}u')
        deck=change(deck,contact_control(pin,original,default,1-default),control)
    deck=change(deck,'VINPUT pedal 0 0.010000',f'VINPUT pedal 0 DC .010 SIN(.010 {AMP_V} {HZ})')
    return deck,at


def run(models,direction,phase,step,resolve_contact=False):
    deck,at=fixture(models,direction,phase,resolve_contact)
    end=at+10*PERIOD_US
    sp.load(deck)
    try:
        sp.cmd('option method=gear itl4=300')
        sp.cmd('save '+' '.join(f'v({n})' for n in (*AUDIO,'cable','tip')))
        sp.cmd(f'tran {step}u {end}u 0 {step}u')
        time=np.array(sp.vector('time'))*1e6
        row=dict(direction=direction,phase=phase,max_step_us=step,plug_command_us=at,
                 deck_sha256=fixture_hash(deck),last_time_us=float(time[-1]) if len(time) else 0.)
        if abs(row['last_time_us']-end)>1e-5:
            return dict(**row,solver_tail=sp.logs[-4:])
        grid=np.linspace(at,at+10*PERIOD_US,5001)
        prior=np.linspace(at-PERIOD_US,at,501)
        nodes={}
        for n in AUDIO:
            y=np.array(sp.vector(f'v({n})'))
            if not np.isfinite(y).all():
                raise ValueError(n)
            # Speaker zero is the electrical load reference. Preserve absolute
            # JR1 and V4 voltages rather than subtracting the played note.
            wave=np.interp(grid,time,y)
            previous=np.interp(prior,time,y)
            nodes[n]=dict(prior_cycle_min_V=float(min(previous)),prior_cycle_max_V=float(max(previous)),
                          prior_cycle_change_V=float(max(abs(previous-np.interp(prior-PERIOD_US,time,y)))),
                          first_cycle_min_V=float(min(wave[:501])),first_cycle_max_V=float(max(wave[:501])),
                          ten_cycle_min_V=float(min(wave)),ten_cycle_max_V=float(max(wave)),
                          last_cycle_min_V=float(min(wave[-501:])),last_cycle_max_V=float(max(wave[-501:])))
            if n=='speaker':
                nodes[n]['first_cycle_energy_J']=float(np.trapezoid(wave[:501]**2/8,grid[:501]*1e-6))
        return dict(**row,nodes=nodes,cable_at_motion_V=float(np.interp(at,time,sp.vector('v(cable)'))))
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')


def main(a):
    source=SIM/'return-equalizer-trim.json'
    models=checked_models(json.loads(source.read_text()),a.sic,a.diode,a.tlv)
    jobs=[(d,phase,step) for d in ('insert','remove','continuous') for phase in PHASES for step in STEPS]
    a.scratch.mkdir(parents=True,exist_ok=True)
    results={}
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        pending={}
        for key in jobs:
            deck,_=fixture(models,key[0],key[1])
            filename=f'{fixture_hash(deck)}-{key[2]}-{digest(Path(__file__))[:12]}.json'
            path=a.scratch/filename
            if path.exists():
                results[key]=json.loads(path.read_text())
            else:
                pending[pool.submit(run,models,*key)]=(key,path)
        for f in as_completed(pending):
            key,path=pending[f]
            row=f.result()
            results[key]=row
            store(path,row)
            print(key,row['last_time_us'],row.get('nodes',{}).get('speaker',{}).get('ten_cycle_max_V'),flush=True)
    retries=[]
    for key in jobs:
        initial=results[key]
        if 'nodes' in initial or key[0]=='continuous':
            continue
        deck,_=fixture(models,key[0],key[1],True)
        path=a.scratch/f'{fixture_hash(deck)}-{key[2]}-{digest(Path(__file__))[:12]}.json'
        if path.exists():
            refined=json.loads(path.read_text())
        else:
            refined=run(models,*key,True)
            store(path,refined)
        retries.append(dict(initial=initial,refined=refined['deck_sha256'],completed='nodes' in refined))
        results[key]=refined
    checks=[]
    for direction in ('insert','remove'):
        for phase in PHASES:
            pair=[results[direction,phase,step] for step in STEPS]
            refs=[results['continuous',phase,step] for step in STEPS]
            check=dict(direction=direction,phase=phase,complete=False)
            if all('nodes' in row for row in (*pair,*refs)):
                def extrema_delta(rows):
                    return max(abs(rows[0]['nodes'][n][k]-rows[1]['nodes'][n][k])
                               for n in AUDIO for k in ('ten_cycle_min_V','ten_cycle_max_V'))
                live_delta,control_delta=extrema_delta(pair),extrema_delta(refs)
                delta=max(live_delta,control_delta)
                def peak(x):
                    v=x['nodes']['speaker']
                    return max(abs(v['ten_cycle_min_V']),abs(v['ten_cycle_max_V']))
                check.update(complete=True,extrema_step_delta_V=delta,within_1mV=delta<.001,
                             live_extrema_step_delta_V=live_delta,control_extrema_step_delta_V=control_delta,
                             live_speaker_peak_V=peak(pair[-1]),continuous_peak_V=peak(refs[-1]),
                             excess_over_continuous_V=max(0.,peak(pair[-1])-peak(refs[-1])))
            checks.append(check)
    owners=[Path(__file__),Path(__file__).with_name('check_return_jack_transfer.py'),source,a.sic,a.diode,a.tlv]
    store(SIM/'return-live-jack.json',dict(checkpoint='CB-427',hardware_verified=False,
          source_sha256={p.name:digest(p) for p in owners},pedal_source_Vpk=AMP_V,
          pedal_DC_mV=DC_MV,Hz=HZ,source_ohm=1000,speaker_ohm=8,scope='Native jack interface with the averaged '
          'bridge candidate and both receiver shunts open. Silent normal source, grounded sleeve, one 0.5 ms gap. '
          'The full-level note is present on the cable before any contact moves. Separate continuous-play controls '
          'use the same stimulus and time window. No reserve, hot-slip, bounce, acoustic or physical qualification.',
          checks=checks,retries=retries,cases=[results[k] for k in jobs]))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('sic','diode','tlv'):
        parser.add_argument(name,type=Path)
    parser.add_argument('--scratch',type=Path,required=True)
    parser.add_argument('--workers',type=int,default=3)
    main(parser.parse_args())
