"""Replay a hot loss of grid bias on the revised 8 ohm, six-tube circuit."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
import json
import re
import sys

import numpy as np
from warm_net import m, hold, protected, fixture_hash
from check_output_bias_loss import fault_deck, FAULT, DELAY, IncompleteTransient
from check_output_shutdown import rolling

SENSE = hold.SENSE+('hold_cap','bias_tap','bias_k','screen_mon','cb506_regdiff','cb506_pass')
GRID = 20e-6


def simulate(deck,end,max_step):
    for step in (max_step, max_step/2, max_step/4):
        try:
            t,w=hold.traces(deck,end,step,SENSE+(('tap_feed',) if 'R40 tap_feed' in deck else ()))
            assert np.all(np.diff(t)>0) and t[-1]>=end-1e-8 and all(np.isfinite(y).all() for y in w.values())
            return t,w,step
        except IncompleteTransient as error:
            print('refining',step,str(error)[0:140],flush=True)
    raise RuntimeError('Transient did not reach requested stop time')


def detect(deck,fault,step):
    # Both detector paths observe the native voltage upstream of the blocking diode.
    probe=fault_deck(deck,fault,None)
    t,w,used=simulate(probe,1.22,step)
    samples=np.arange(.60,1.22,.00025)
    sense=np.interp(samples,t,w['bias_out'])
    assert float(max(sense[samples<FAULT-.001])) < -30., (fault,max(sense[samples<FAULT-.001]))
    result={}
    for tag,threshold in (('A',-30.05),('B',-29.95)):
        hit=(samples>=FAULT)&(sense>=threshold)
        idx=np.flatnonzero(hit)
        result[tag]=None if not len(idx) else float(samples[idx[0]]+.00025)
    return dict(sha256=fixture_hash(probe), step_s=used, commands_s=result)


def stress(case,deck,when):
    timing=fault_deck(deck,case['fault'],when)
    end=case.get('end',1.8)
    t,w,step=simulate(timing,end,case['step'])
    stamp=np.arange(round(end/GRID)+1)*GRID
    waves={k:np.interp(stamp,t,y) for k,y in w.items()}
    before=(stamp>=FAULT-.1)&(stamp<FAULT)
    prev=(stamp>=FAULT-.2)&(stamp<FAULT-.1)
    after=stamp>=FAULT
    n=round(.1/GRID)
    def resistor(key):
        return float(re.search(r'(?m)^'+key+r' \S+ \S+ (\S+)',deck)[1])
    def metrics(v):
        return dict(prefault_mean=float(v[before].mean()),peak_after=float(max(v[after])),
                    mean100_max_after=float(max(rolling(v,n)[stamp[n-1:]>=FAULT])),end100_mean=float(v[-n:].mean()))
    tubes={}
    for i in 'ab':
        plate=waves['ot_p'+i]
        screen=waves['el34_s'+i]
        cath=waves['k_'+i]
        feed=(waves['screen_limited']-screen)/resistor('R41')
        ia=(waves['p'+i+'_w']-plate)/resistor('RPA')
        tubes[i]=dict(plate_W=metrics(ia*(plate-cath)),screen_feed_W=metrics(feed*(screen-cath)),
                      feed_resistor_W=metrics((feed**2)*resistor('R41')))
    r40=(waves.get('tap_feed',waves['bias_tap'])-waves['bias_k'])**2/1000
    r17=(waves['b_pre']-waves['b_early'])**2/10000
    rail_end={n:float(waves[n][-1]) for n in ('b_main','b_screen','screen_limited','screen_mon','b_pre','b_early','bias_grid','hold_cap')}
    result=dict(hash=fixture_hash(timing),step_s=step,stop_s=end,samples=len(t),
        prior_grid_V=float(waves['bias_grid'][before].mean()),
        grid_mean_drift_V=float(waves['bias_grid'][before].mean()-waves['bias_grid'][prev].mean()),
        prior_reserve_V=float(waves['hold_cap'][before].mean()), prior_native_V=float(waves['bias_out'][before].mean()),
        tubes=tubes,R40_W=metrics(r40),R17_W=metrics(r17),R40_event_J=float(np.trapezoid(r40[after],stamp[after])),
        primary_end_rms_A=float(np.mean(waves['primary_A'][-n:]**2)**.5), end_V=rail_end,
        monitor_permits_restart=all(abs(x)<=4 for k,x in rail_end.items() if k not in ('bias_grid','hold_cap')),
        regulator_extrema_V=[float(min(waves['cb506_regdiff'][after])),float(max(waves['cb506_regdiff'][after]))])
    if when is not None:
        pos=np.searchsorted(stamp,when+DELAY)
        result.update(open_s=when+DELAY, grid_at_open_V=float(waves['bias_grid'][pos]),
                      bank_at_open_V=float(waves['b_main'][pos]))
    return result


def one(job):
    index,case,folder=job
    source=(folder/f"basis-{case['line']}.cir").read_text()
    deck=protected(source,case['uF'])
    cache=folder/f'bias-{index:02}.json'
    key=sha256((fixture_hash(deck)+json.dumps(case)+sha256(Path(__file__).read_bytes()).hexdigest()).encode()).hexdigest()
    if cache.exists() and json.loads(cache.read_text())['key']==key:
        return json.loads(cache.read_text())
    print('bias',index,case,flush=True)
    trip=detect(deck,case['fault'],case['step'])
    times=list(trip['commands_s'].values())
    assert None not in times, (case,trip)
    # A disabled. B detects the fault at the less negative end of its voltage range.
    when=max(times)
    result=stress(case,deck,when)
    data=dict(key=key,case=case,trip=trip,observed=result)
    cache.write_text(json.dumps(data,allow_nan=False))
    print('done',index,when,round(max(z['plate_W']['mean100_max_after'] for z in result['tubes'].values()),3),result['end_V']['b_main'],flush=True)
    return data


def cases():
    for v in (235.4,108,198,242,132,120,220):
        yield dict(line=v,fault='C28 short',step=35e-6,uF=8.)
    for v in (108,235.4,242):
        for f in ('D7 short','R40 open'):
            yield dict(line=v,fault=f,step=35e-6,uF=8.)
    yield dict(line=235.4,fault='C28 short',step=35e-6,uF=0.)
    yield dict(line=235.4,fault='C28 short',step=17.5e-6,uF=8.)
    yield dict(line=235.4,fault='C28 short',step=35e-6,uF=8.,end=4.)


def main(folder,ids):
    jobs=[(i,c,folder) for i,c in enumerate(cases()) if not ids or i in ids]
    with ProcessPoolExecutor(max_workers=3) as pool:
        rows=list(pool.map(one,jobs))
    if ids:
        return
    out=dict(scope='Simulated hot quiet condition. One failed detector. Open one primary path 20 ms after surviving bias detector. Separate sensing, assumed action and an 8 uF effective reserve. 1 kHz drive disabled.',
             limits='Fixed bias trim. 100 ms moving averages on a 20 us grid. Screen feed includes ancillary load. No thermal impedance, validated arc interruption or real tube mismatch. R40 feed open has zero current after opening.',
             hardware_verified=False, rows=rows)
    (m.OUT/'bias-loss.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    main(Path(sys.argv[1]),[int(s) for s in sys.argv[2:]])
