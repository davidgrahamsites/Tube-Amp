"""Refine the 220 V Drive profile. Retain selected full-precision terminal histories for an independent check."""
from pathlib import Path
import json
import sys
import numpy as np
import profiles
from profiles import w,E,sha,dump

SCREENS='screen_limited screen_mon ot_pa ot_pb pa_w pb_w k_a k_b sense_a sense_b el34_ga el34_gb el34_sa el34_sb'
PHASE='pi_p1 pi_p2 grid_a_feed grid_b_feed bias_grid speaker envelope'
OTHER='htct b_screen b_pre dr_cf dr_p3 midt dr_feed'
KEPT=['v('+n+')' for n in (SCREENS+' '+PHASE+' '+OTHER).split()]+['@dsteera[id]','@dsteerb[id]']


def run(folder,steps):
    deck,x=profiles.make(folder,220,steps,'drive')
    assert steps>=128
    parts=dict(w.cards(deck))
    rest=[a for a in KEPT if a not in w.probes(parts)]
    assert all(k[2:-1] in deck.lower().split() for k in rest if k.startswith('v(')),rest
    probes=sorted(set(w.probes(parts)+KEPT+['v(power_a)','v(power_b)','v(z_ma)']))
    base=E/'loss-drive-220-64.json'
    assert w.read(base)['fixture']==x['fixture']
    script=Path(__file__)
    x.update(capture_script=sha(script),coarse_profile=sha(base))
    target=E/f'loss-drive-220-{steps}.json'
    where=folder/f'drive-terminals-220-{steps}.npz'
    if target.exists() and where.exists():
        saved=w.read(target)
        assert all(saved[k]==v for k,v in x.items()) and saved['raw_sha256']==sha(where)
        print('drive_terminals.py verified',where.name)
        return
    print('drive_terminals.py',steps,len(probes),len(KEPT),'extra',rest,x['fixture'],flush=True)
    end=.9
    t,v=w.simulate(deck,probes,end,steps)
    assert min(t)<end-.20 and abs(t[-1]-end)<1.e-10
    raw={'time':t,**{k:v[k] for k in KEPT}}
    assert all(a.dtype==np.float64 and len(a)==len(t) for a in raw.values())
    temp=where.with_suffix('.part.npz')
    np.savez_compressed(temp,**raw,fixture=x['fixture'],steps=steps)
    with np.load(temp,allow_pickle=False)as check:
        assert all(np.array_equal(check[k],r) for k,r in raw.items())
    temp.replace(where)
    windows=[]
    for stop in (end-.1,end):
        q=w.interval(t,v,parts,stop,.1)
        q['additional_W']=profiles.extra(t,v,stop)
        windows.append(q)
    assert max(q['max_step_us'] for q in windows)<=1000.01/steps
    assert x['capture_script']==sha(script) and x['coarse_profile']==sha(base)
    x.update(raw_sha256=sha(where),vectors=KEPT,samples=len(t),windows=windows,hardware_verified=False,release=False)
    dump(target,x)
    print('drive_terminals.py',target.name,x['raw_sha256'],len(t),[q['fundamental_W']for q in windows],flush=True)


if __name__=='__main__':run(Path(sys.argv[1]),int(sys.argv[2]))
