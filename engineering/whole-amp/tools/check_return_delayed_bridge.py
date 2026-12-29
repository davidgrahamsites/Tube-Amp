"""Restore the powered bridge on the complete DC-settled receiver at two plug delays."""
from concurrent.futures import ProcessPoolExecutor, as_completed
import json
from pathlib import Path
import sys

import numpy as np

from check_return_bridge_mute import circuit, SIM, sp, MAKE_US, RELEASE_US, MUTE_US, AUDIO
from check_return_bridge_waveform import change
from check_return_playing_matrix import digest, store
from return_pedal_reference import checked_models, fixture_hash

STEPS = (20.,10.)
DELAYS_MS = (1000, 2400)


def measure(models, dc, delay_ms, step_us):
    release=MAKE_US+delay_ms*1000
    end=release+3250
    deck=circuit(models,dc,'release_bridge_mute')
    old=f'Vmute419 mute419 0 PWL(0 0 {MUTE_US}u 0 {MUTE_US+.05}u 3.3 {RELEASE_US}u 3.3 {RELEASE_US+.05}u 0)'
    new=old.replace(f' {RELEASE_US}u 3.3 {RELEASE_US+.05}u 0',f' {release}u 3.3 {release+.05}u 0')
    deck=change(deck,old,new)
    sp.load(deck)
    try:
        sp.cmd('option method=gear itl4=300')
        sp.cmd('save v(speaker) v(fx_return) v(pi_g1) v(signal) v(fp) v(fn) i(lmag)')
        sp.cmd(f'tran {step_us}u {end}u 0 {step_us}u')
        t=1e6*np.array(sp.vector('time'))
        row=dict(pedal_DC_mV=dc,delay_ms=delay_ms,step_us=step_us,
                 completed_us=float(t[-1]),deck_sha256=fixture_hash(deck))
        if t[-1]<end-.0001:
            return dict(**row,solver_tail=sp.logs[-5:])
        grid=np.r_[release,t[t>release]]
        row['largest_actual_release_step_us']=float(max(np.diff(grid)))
        if row['largest_actual_release_step_us']>step_us+1e-6:
            raise RuntimeError('Local observation step exceeded',row)
        metrics={}
        for n in (*AUDIO,'signal','fp','fn'):
            y=np.array(sp.vector(f'v({n})'))
            if not np.isfinite(y).all():
                raise ValueError(n)
            pre=float(np.interp(MUTE_US-1,t,y))
            just=float(np.interp(release,t,y))
            z=np.r_[just,y[t>release]]-pre
            metrics[n]=dict(before_V=pre,at_release_V=just,min_V=float(min(z)),max_V=float(max(z)),
                            signed_peak_V=float(z[np.argmax(abs(z))]))
            if n=='speaker':
                metrics[n]['energy_into_8ohm_J']=float(np.trapezoid(z*z/8,grid*1e-6))
                prewave=y[(t>=MUTE_US) & (t<release)]-pre
                metrics[n]['between_mute_and_restart_peak_V']=float(prewave[np.argmax(abs(prewave))])
        mag=np.array(sp.vector('i(lmag)'))
        row['magnetizing_A_at_release']=float(np.interp(release,t,mag))
        return dict(**row,nodes=metrics)
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')


def main(paths):
    source=SIM/'return-equalizer-trim.json'
    models=checked_models(json.loads(source.read_text()),*paths)
    jobs=[(dc,delay,step) for delay in DELAYS_MS for dc in (0,-10,10) for step in STEPS]
    results={}
    with ProcessPoolExecutor(max_workers=4) as pool:
        futures={pool.submit(measure,models,*k):k for k in jobs}
        for f in as_completed(futures):
            k=futures[f]
            results[k]=f.result()
            print(k,results[k].get('nodes',{}).get('speaker',{}).get('signed_peak_V'),flush=True)
    front=SIM/'return-pedal-settling.json'
    reference=json.loads(front.read_text())
    checks=[]
    for delay in DELAYS_MS:
        for dc in (0,-10,10):
            a,b=[results[dc,delay,step] for step in STEPS]
            row=dict(delay_ms=delay,pedal_DC_mV=dc,verified=False)
            if 'nodes' in a and 'nodes' in b:
                delta=max(abs(a['nodes'][n][k]-b['nodes'][n][k]) for n in AUDIO for k in ('min_V','max_V'))
                sample=next(s for c in reference['cases'] if c['step_us']==20 and c['pedal_DC_mV']==dc
                            for s in c['samples'] if s['after_make_ms']==delay)
                error=abs(10*b['nodes']['signal']['at_release_V']-sample['command_V'])
                row.update(extrema_delta_V=delta,upstream_control_delta_V=error,
                           verified=delta<.001 and error<.0001)
            checks.append(row)
    owners=[Path(__file__),Path(__file__).with_name('check_return_bridge_mute.py'),source,front,*paths]
    store(SIM/'return-delayed-bridge.json',dict(checkpoint='CB-422',hardware_verified=False,
          source_sha256={p.name:digest(p) for p in owners},checks=checks,
          cases=[results[k] for k in jobs],observation_after_release_us=3250,
          scope='Uninterrupted solution from before jack motion through delayed reenable. Both receiver shunts remain open. '
                'Healthy averaged bridge, quiet pedal; same assumed pin response, grounded sleeve, no bounce. '
                'No automatic jack detection, physical restart waveforms, or acoustic criterion.'))


if __name__=='__main__':
    main(list(map(Path,sys.argv[1:])))
