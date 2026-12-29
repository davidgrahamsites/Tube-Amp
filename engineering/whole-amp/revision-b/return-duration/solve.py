"""One transient in one process. Save scalars only inside this folder."""
from pathlib import Path
from unittest.mock import patch
import json
import os
import resource
import sys
import numpy as np
import settings as choice
from settings import HERE,hold,v,rm,sha,read

CODES = {p.name:sha(p) for p in (Path(__file__),Path(choice.__file__),choice.trial.FULL,Path(hold.__file__))}
RIG = hold.SP


def measure(deck,q,n,cycles):
    hz = q['hz']
    step = 1/(hz*n)
    end = cycles/hz
    # Select only necessary nodes. Use full energy checks for the first and last two cycles.
    keys = ('srcp','srcn','legp','legn','fp','fn','aftercu','winding','port','fx_return','pedal')
    RIG.load(deck)
    try:
        RIG.cmd('option itl4=300 method=gear')
        RIG.cmd('save '+' '.join(f'v({name})'for name in keys)+' i(veqsense)')
        RIG.cmd(f'tran {step:.12g} {end:.12g} 0 {step:.12g}')
        t = np.asarray(RIG.vector('time'))
        assert abs(t[-1]-end)<1e-10 and 0<min(np.diff(t))<=max(np.diff(t))<=step*1.0001
        w={name:np.asarray(RIG.vector(f'v({name})')) for name in keys}
        w['filter_draw']=-np.asarray(RIG.vector('veqsense#branch'))
        assert all(np.isfinite(a).all() and t.shape==a.shape for a in w.values())
    finally:
        RIG.cmd('destroy all')
        RIG.cmd('remcirc')
    marks=sorted({i for j in (18,36,72,180,240,360,540,720,cycles) if j<=cycles for i in (j-1,j)})
    with patch.object(v.j.cm,'SWITCH',q['switch_ohm']):
        loads = [v.j.cm.cycle(t,w,hz,deck,i,q['pf']) for i in marks]
    assert max(abs(a['error_W']) for a in loads)<.001
    assert all(0<a['limits_V'][0] and a['limits_V'][1]<15 for a in loads)
    ref=rm.trial.levels(t,w['fx_return'],hz)['fundamental_Vpk']
    phase = np.arange(8192)/8192
    rows = []
    limits=rm.LIMITS[str(hz)]
    for j in range(17,cycles+1):
        left=max(0,np.searchsorted(t,(j-1)/hz)-1)
        right=np.searchsorted(t,j/hz)+1
        x=(j-1+phase)/hz
        def level(k):
            a=np.interp(x,t[left:right],w[k][left:right])
            b=abs(2*np.fft.rfft(a-a.mean())/len(a))
            return float(b[1]),float(100*np.linalg.norm(b[2:11])/b[1])
        signal=level('pedal')[0]
        assert abs(signal-1.35)<max(2e-6,6/n**2)
        V,h=level('fx_return')
        if j>=18:
            rows.append(dict(cycle=j,peak_V=V,margin_V=min(V-limits[0],limits[1]-V),
                      increment_V=V-previous,input_V=signal,harmonic_pct=h))
        previous=V
    assert abs(rows[0]['peak_V']-ref)<1e-7
    marked = [row for row in rows if row['cycle'] in marks]
    return dict(samples=len(t),limits_V=limits,checked_cycles=len(rows),levels=marked,
                minimum=min(rows,key=lambda x:x['margin_V']),maximum=max(rows,key=lambda x:x['peak_V']),
                loads=loads)


def single(folder, tag, member, n, cycles, cg, div, track, switch=None):
    assert 600<=n<=2400 and 18<=cycles and n*cycles<=432000
    q=choice.setting(member,cg,div,track,switch)
    _,_,d,fit=choice.deck(folder,member,q)
    print('solve.py',tag,member,n,cycles,fit['transient'][:12],flush=True)
    observations=measure(d,q,n,cycles)
    r=dict(name=tag,member=member,request=q,fit=fit,steps=n,cycles=cycles,inputs=CODES,
           results=observations,hardware_verified=False,release=False)
    path=HERE/f'{tag}.json'
    peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    print('solve.py done',tag,observations['levels'][0]['peak_V'],observations['levels'][-1]['peak_V'],
          observations['minimum']['margin_V'],'peak RSS',peak,flush=True)
    assert peak<350000000 and CODES['solve.py']==sha(Path(__file__))
    path.write_text(json.dumps(r,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n')


if __name__=='__main__':
    assert __debug__ and all(os.environ.get(k)=='1' for k in
        ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'))
    folder,tag,member,n,cycles,cg,div,track,*extra=sys.argv[1:]
    assert tag.replace('-','').isalnum()
    single(Path(folder),tag,int(member),int(n),int(cycles),float(cg),float(div),float(track),*map(float,extra))
