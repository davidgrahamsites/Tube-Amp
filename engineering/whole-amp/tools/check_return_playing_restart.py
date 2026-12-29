"""Compare bridge restart on a sustained pedal note to uninterrupted playback."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from check_return_bridge_mute import AUDIO, MUTE_US, RELEASE_US, MAKE_US, SIM, circuit
from check_return_bridge_waveform import change, sp
from check_return_playing_matrix import digest, store
from return_pedal_reference import checked_models, fixture_hash

HZ = 440.
AMPLITUDE_V = .010
PERIOD_US = 1e6/HZ
START_US = MAKE_US + 2.4e6
TONE_US = START_US - 40*PERIOD_US
STOP_US = START_US + 10*PERIOD_US
STEPS = (20., 10.)
PHASES = ('positive_crest', 'negative_crest', 'rising_zero', 'falling_zero')
GRID_US = 2.
NODES = (*AUDIO, 'signal', 'tip')


def playing_deck(models, dc_mv, release_us, resolve_edge=False):
    mode = 'enabled' if release_us is None else 'release_bridge_mute'
    deck = circuit(models, dc_mv, mode)
    dc = dc_mv/1000
    deck = change(deck, f'VINPUT pedal 0 {dc:.6f}',
                  f'VINPUT pedal 0 DC {dc} SIN({dc} {AMPLITUDE_V} {HZ} {TONE_US:.12f}u)')
    if release_us is not None:
        prefix = f'Vmute419 mute419 0 PWL(0 0 {MUTE_US}u 0 {MUTE_US+.05}u 3.3'
        knots = ''
        if resolve_edge:
            crossing = .05*(3.3-1.55)/3.3
            for delta in (crossing-.001, crossing, crossing+.001):
                knots += f' {release_us+delta:.12f}u {3.3*(1-delta/.05):.12f}'
        deck = change(deck, f'{prefix} {RELEASE_US}u 3.3 {RELEASE_US+.05}u 0)',
                      f'{prefix} {release_us:.12f}u 3.3{knots} {release_us+.05:.12f}u 0)')
    return deck


def wave_key(identity, step):
    return sha256(f'{identity} {step} {STOP_US} {NODES} {MUTE_US} {START_US} {PERIOD_US} gear300-v1'.encode()).hexdigest()


def solve(models, dc, release, step, scratch, resolve_edge=False):
    deck = playing_deck(models,dc,release,resolve_edge)
    identity = fixture_hash(deck)
    key = wave_key(identity,step)
    saved = scratch/(key+'.npz')
    if saved.exists():
        return str(saved)
    if saved.with_suffix('.json').exists():
        return str(saved.with_suffix('.json'))
    sp.load(deck)
    try:
        sp.cmd('option method=gear itl4=300')
        sp.cmd('save '+' '.join(f'v({n})' for n in NODES))
        sp.cmd(f'tran {step}u {STOP_US:.12f}u 0 {step}u')
        time = 1e6*np.array(sp.vector('time'))
        if len(time)==0 or abs(time[-1]-STOP_US)>1e-5:
            failed = saved.with_suffix('.json')
            store(failed,dict(incomplete=True,release_us=release,step_us=step,
                              last_time_us=float(time[-1]) if len(time) else None,
                              deck_sha256=identity,solver_tail=sp.logs[-4:]))
            return str(failed)
        keep = time >= START_US-3*PERIOD_US
        data = {'t':time[keep], 'deck_hash':identity}
        for n in NODES:
            y = np.array(sp.vector(f'v({n})'))
            if not np.isfinite(y).all():
                raise ValueError(n)
            data[n] = y[keep]
            data[n+'_idle'] = float(np.interp(MUTE_US-1,time,y))
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')
    pending = saved.with_suffix('.tmp')
    with pending.open('wb') as f:
        np.savez_compressed(f,**data)
    pending.replace(saved)
    return str(saved)


def phase_times(reference):
    t = np.linspace(START_US,START_US+PERIOD_US,4097)
    u = 10*np.interp(t,reference['t'],reference['signal'])
    times = {phase:float(t[idx]) for phase,idx in zip(PHASES[:2],(np.argmax(u),np.argmin(u)))}
    for name,sign in [('rising_zero',1),('falling_zero',-1)]:
        y = sign*u
        indices = np.flatnonzero((y[:-1] <= 0) & (y[1:] > 0))
        if len(indices)!=1:
            raise ValueError((name,indices))
        i = indices[0]
        times[name] = float(t[i]-y[i]*(t[i+1]-t[i])/(y[i+1]-y[i]))
    return times


def compare(reference, restart, release):
    # Align at identical absolute times. The difference contains missing signal
    # as well as excess transient and cannot be interpreted as isolated pop energy.
    grid = np.linspace(release,release+8*PERIOD_US,1+int(np.ceil(8*PERIOD_US/GRID_US)))
    cycle = grid <= release+PERIOD_US
    nodes = {}
    for n in AUDIO:
        baseline = np.interp(grid,reference['t'],reference[n]) - reference[n+'_idle']
        actual = np.interp(grid,restart['t'],restart[n]) - restart[n+'_idle']
        err = actual-baseline
        pk = float(max(abs(baseline)))
        outside = np.flatnonzero(abs(err) > .05*pk)
        recovery = None
        if len(outside)==0:
            recovery=0.
        elif grid[outside[-1]] < grid[-1]-PERIOD_US:
            recovery=float(grid[outside[-1]+1]-release)
        nodes[n]=dict(continuous_peak_V=pk,continuous_at_restore_V=float(baseline[0]),
                      first_cycle_peak_V=float(max(abs(actual[cycle]))),
                      first_cycle_max_error_V=float(max(abs(err[cycle]))),
                      first_cycle_excess_above_reference_envelope_V=float(max(0,max(abs(actual[cycle]))-pk)),
                      last_cycle_max_error_V=float(max(abs(err[grid>grid[-1]-PERIOD_US]))),
                      enters_5pct_band_us=recovery)
        if n=='speaker':
            nodes[n]['first_cycle_squared_difference_J']=float(np.trapezoid(err[cycle]**2/8,grid[cycle]*1e-6))
            nodes[n]['eight_cycle_load_energy_J']=float(np.trapezoid(actual**2/8,grid*1e-6))
            nodes[n]['eight_cycle_continuous_energy_J']=float(np.trapezoid(baseline**2/8,grid*1e-6))
    cmd = 10*float(np.interp(release,restart['t'],restart['signal']))
    t = np.linspace(release-PERIOD_US,release,1025)
    control = np.interp(t,reference['t'],reference['speaker'])
    prior = np.interp(t-PERIOD_US,reference['t'],reference['speaker'])
    held = np.interp(t,restart['t'],restart['speaker'])-restart['speaker_idle']
    return dict(nodes=nodes,command_at_release_V=cmd,
                pre_release_muted_speaker_peak_V=float(max(abs(held))),
                continuous_prior_cycle_delta_V=float(max(abs(control-prior))),
                precontact_V4_grid_V=float(restart['pi_g1_idle']),
                pedal_tip_at_restore_V=float(np.interp(release,restart['t'],restart['tip'])),
                restore_us=release,stop_us=float(restart['t'][-1]),
                deck_sha256=str(restart['deck_hash']),continuous_deck_sha256=str(reference['deck_hash']))


def main(args):
    source=SIM/'return-equalizer-trim.json'
    models=checked_models(json.loads(source.read_text()),args.sic,args.diode,args.tlv)
    args.scratch.mkdir(parents=True,exist_ok=True)
    receipts=[]
    incomplete=[]
    figure={}
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        pending={pool.submit(solve,models,dc,None,step,args.scratch):(dc,step)
                 for dc in (-10,10) for step in STEPS}
        refs={}
        for f in as_completed(pending):
            key=pending[f]
            refs[key]=f.result()
            print('continuous',key,flush=True)
        futures={}
        for dc in (-10,10):
            with np.load(refs[dc,min(STEPS)]) as reference:
                times=phase_times(reference)
            for phase,release in times.items():
                for step in STEPS:
                    f=pool.submit(solve,models,dc,release,step,args.scratch)
                    futures[f]=(dc,phase,release,step)
        for f in as_completed(futures):
            dc,phase,release,step=futures[f]
            path = Path(f.result())
            if path.suffix=='.json':
                attempts=[json.loads(path.read_text())]
                path=Path(solve(models,dc,release,step,args.scratch,True))
                if path.suffix=='.json':
                    attempts.append(json.loads(path.read_text()))
                incomplete.append(dict(pedal_DC_mV=dc,phase=phase,step_us=step,attempts=attempts,
                                       recovered=path.suffix=='.npz'))
            if path.suffix=='.json':
                continue
            with np.load(refs[dc,step]) as ref, np.load(path) as playing:
                row=compare(ref,playing,release)
                if dc==10 and step==min(STEPS) and phase in ('negative_crest','rising_zero'):
                    rel=np.linspace(-500.,4500.,501)
                    figure[phase]=dict(time_ms=(rel/1000).tolist())
                    for label,data in [('continuous',ref),('restored',playing)]:
                        figure[phase][label+'_V']=(np.interp(release+rel,data['t'],data['speaker'])-
                                                  data['speaker_idle']).tolist()
            receipts.append(dict(pedal_DC_mV=dc,phase=phase,step_us=step,**row))
            print(dc,phase,step,row['nodes']['speaker']['first_cycle_max_error_V'],flush=True)
    checks=[]
    for dc in (-10,10):
        for phase in PHASES:
            pair=sorted((r for r in receipts if r['pedal_DC_mV']==dc and r['phase']==phase),
                        key=lambda r:r['step_us'])
            if len(pair)!=2:
                checks.append(dict(pedal_DC_mV=dc,phase=phase,within_1mV=False,completed_steps=len(pair)))
                continue
            a,b=pair
            dif=max(abs(a['nodes'][n][k]-b['nodes'][n][k]) for n in AUDIO
                    for k in ('first_cycle_peak_V','first_cycle_max_error_V'))
            speaker_delta=abs(a['nodes']['speaker']['first_cycle_max_error_V']-
                              b['nodes']['speaker']['first_cycle_max_error_V'])
            checks.append(dict(pedal_DC_mV=dc,phase=phase,peak_step_delta_V=dif,
                               speaker_error_step_delta_V=speaker_delta,within_1mV=dif<.001))
    owners=[Path(__file__),Path(__file__).with_name('check_return_bridge_mute.py'),
            source,args.sic,args.diode,args.tlv]
    store(SIM/'return-playing-restart.json',dict(checkpoint='CB-423',hardware_verified=False,
          source_sha256={p.name:digest(p) for p in owners},pedal_peak_V=AMPLITUDE_V,frequency_Hz=HZ,
          pedal_source_ohm=1000,tone_start_us=TONE_US,earliest_restore_us=START_US,
          checked_cycles=8,comparison_grid_max_us=GRID_US,checks=checks,incomplete=incomplete,figure=figure,
          cases=sorted(receipts,key=lambda r:(r['pedal_DC_mV'],PHASES.index(r['phase']),r['step_us'])),
          scope='CB-422 bridge, J4 and loaded receiver. Tone starts at zero 40 cycles before first possible '
                'restart. Restore phase is measured on the actual differential bridge command. Both receiver '
                'shunts stay open. Advance mute and release are imposed. Filter and winding tolerances, silicon '
                'mute transitions, actual jack contact timing and listening behavior remain unmeasured.'))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('sic','diode','tlv'):
        parser.add_argument(name,type=Path)
    parser.add_argument('--scratch',type=Path,required=True)
    parser.add_argument('--workers',type=int,default=4)
    main(parser.parse_args())
