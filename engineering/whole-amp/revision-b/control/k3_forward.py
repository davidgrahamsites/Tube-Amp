"""Add the TVS forward branch to K3. Keep the original positive-only trials available."""
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
import json
import numpy as np
import k3_series as series
from k3_transients import sp


def replay(item,drop,cap,step=2e-6):
    specimen=dict(item['scope'],step=step)
    n=1 if specimen['stack']=='one short' else 2
    floor=n*drop
    disabled=specimen['path'].startswith('suppressor')
    vectors={}
    load,read=sp.load,sp.vector
    def modify(deck):
        assert item['deck_sha256']==sha256(deck.encode()).hexdigest()
        prefix='Cnear collector 0 '
        assert deck.count(prefix+'100p')==1
        deck=deck.replace(prefix+'100p',prefix+str(cap)+'p')
        if not disabled:
            assert 'Bprotect ' in deck and '.options' in deck
            deck=deck.replace('.options',f'Breturn 0 collector I=max(0,-V(collector)-{floor})/.2\n.options')
        vectors['hash']=sha256(deck.encode()).hexdigest()
        return load(deck)
    def capture(name):
        a=read(name)
        if name in ('time','v(collector)','i(lfield)'):vectors[name]=np.array(a)
        return a
    with patch.object(sp,'load',modify),patch.object(sp,'vector',capture):
        q=series.simulate((item['index'],specimen))
    q['parent_sha256']=q.pop('deck_sha256')
    q['deck_sha256']=vectors['hash']
    t=vectors['time']
    v=vectors['v(collector)']
    forward=np.zeros_like(v) if disabled else np.maximum(0,-v-floor)/.2
    f=vectors['i(lfield)']
    threshold=series.k.BASE[specimen['case']]['dropout_trial_A']
    settled=q['settled_trial_s']
    # The original crossing uses the first fall. Retain every subsequent crossing.
    safe=float(np.max(abs(f[t>=settled])))
    above=np.flatnonzero(abs(f)>=threshold)
    last=float(t[above[-1]+1]+.005)
    if last>=t[-1]:raise ValueError(('Extend record to cover settling',last))
    again=np.diff((abs(f)>=threshold).astype(int))==1
    q.update(reentered=bool(again.any()),reentries=int(again.sum()),delayed_s=last-settled,
             after_last_A=float(np.max(abs(f[t>=last]))))
    assert q['after_last_A']<threshold
    q.update(parts=n,open_chain=disabled,forward_per_part_V=drop if not disabled else None,
             Cnear_pF=cap,forward_peak_A=float(max(forward)),forward_J=float(np.trapezoid(-v*forward,t)),
             max_after_settled_A=safe,last_cross_bound_s=last)
    return q


def cases(raw):
    for q in raw:
        yield q,1.1,100
    for q in raw:
        s=q['scope']
        if s['path']!='both open' or s['variant']!='voltage':continue
        for drop in (.55,1.1,2.0):
            for cap in (100,500,2000,5000):
                if cap!=100 or drop!=1.1:yield q,drop,cap
    for q in raw:
        s=q['scope']
        if s['path'] in ('both','local resistor short','suppressor open') and s['uH']==100:
            yield q,1.1,5000


def summary(rows):
    return dict(**series.limits(rows),reentries=sum(q['reentered'] for q in rows),
               delay_max_s=max(q['delayed_s'] for q in rows),end_s=max(r['last_cross_bound_s'] for r in rows),
               forward_peak_A=max(q['forward_peak_A'] for q in rows),
               forward_J=max(q['forward_J'] for q in rows),
               both_directions_J=max(q['forward_J']+q['TVS_event_J'] for q in rows))


def extremes(rows):
    indexes=[]
    for key in ('delayed_s','last_cross_bound_s','collector_peak_V','collector_min_V','forward_peak_A','forward_J',
                'TVS_event_J','switch_event_J'):
        for f in ('one short','pair','mixed'):
            pick=max((n for n,q in enumerate(rows) if q['scope']['stack']==f),key=lambda i:abs(rows[i][key]))
            if pick not in indexes:indexes.append(pick)
    return indexes


def run():
    src=series.E/'k3-series.json'
    a=json.loads(src.read_text())
    for f,h in a['sources'].items():assert sha256((series.k.W/f).read_bytes()).hexdigest()==h,f
    jobs=list(cases(a['rows']))
    x=[]
    for j,job in enumerate(jobs):
        if j%20==0:print('k3_forward.py',j,len(jobs),flush=True)
        x.append(replay(*job))
    pairs=[]
    for j in extremes(x):
        orig=x[j]
        q=replay(*jobs[j],step=.5e-6)
        change={k:q[k]-orig[k] for k in ['settled_trial_s','collector_peak_V','collector_min_V',
                'forward_peak_A','forward_J','TVS_event_J','TVS_peak_A']}
        pairs.append(dict(before=j,delta=change,after=q))
    fine=[a['after'] for a in pairs]
    rows=x+fine
    stat=dict(all=summary(rows),nominal=summary(x[:len(a['rows'])]),refined=summary(fine),
              suppressor_open=summary([q for q in rows if q['open_chain']]),
              other=summary([q for q in rows if q['scope']['path']!='both open']),
              both_open=summary([q for q in rows if q['scope']['path']=='both open']))
    report=dict(native_change=False,hardware_verified=False,prior_sha256=sha256(src.read_bytes()).hexdigest(),
       source_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),summary=stat,rows=x,refinements=pairs,
       method='Add one aggregate 0.2 ohm forward path for the unidirectional suppressors. Open it for a broken chain. Sweep assumed forward drops and total collector capacitance. Check the last crossing with the absolute coil current. No reverse Q2 model, package inductance, nonlinear capacitance, TVS recovery or contact data.')
    (series.E/'k3-forward.json').write_text(json.dumps(report,indent=1,allow_nan=False)+'\n')
    print('k3_forward.py',stat['all'])
    assert stat['all']['max_V']<series.VCEO and stat['all']['end_s']<series.TARGET


if __name__=='__main__':run()
