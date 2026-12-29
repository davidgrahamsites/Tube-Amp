"""Compare passive limits on the gain pulse. Do not add a clipping path without normal-drive checks."""
from pathlib import Path
from itertools import product
import json
import sys
import numpy as np
import drive_survey as cases
import drive_faults as d
from drive_response import frequencies
from drive_feed import f,rewrite
from hashlib import sha256


def protection(deck,ohms,limit,cap=3.,rd=20.):
    assert deck.count('C9 DR_GAIN_W DR_G2 ')==1
    x=deck.replace('C9 DR_GAIN_W DR_G2 ','C9 DR_GAIN_W D_PEAK ')
    x+=f'Rdelay D_PEAK DR_G2 {ohms}\n'
    if limit:
        x+=f'Bprotect DR_G2 DR_K2 I=URAMP(V(DR_G2,DR_K2)-{limit})/{rd}\nCpar DR_G2 DR_K2 {cap}p\n'
    return x


def hit(seed,n,rs,limit,cap=3.,rd=20.,step=1.e-5,stop=.092,rise=1.e-8,short=.001):
    case=list(cases.survey())[n]
    fault=case['fault']
    knobs=case['knobs']
    settings={k:v for k,v in case.items() if k not in ('rise','step','end','fault','cold','knobs')}
    text=protection(d.trim(seed,knobs,**settings),rs,limit,cap,rd)
    a,b=next(line.split()[1:3] for line in text.splitlines() if line.startswith(fault+' '))
    x=text+f'Vattack fire 0 PWL(0 0 .001 0 {.001+rise} 1)\nBbad {a} {b} I=v({a},{b})*(1e-14+v(fire)/{short})\n.end\n'
    dc,t,z=d.src.solve(x,d.PANEL+d.PROBES+['d_peak'],step,stop)
    g=z['dr_g2']-z['dr_k2']
    watts=(z['d_peak']-z['dr_g2'])**2/rs
    clamp=np.maximum(g-limit,0.)/rd if limit else np.zeros_like(t)
    k=max(d.PANEL,key=lambda k:max(abs(z[k])))
    return dict(hash=sha256(x.encode()).hexdigest(),case=n,rs=rs,limit=limit,cap_pF=cap,resistance=rd,
        step_s=step,stop_s=stop,rise_s=rise,short=short,grid_V=float(max(g)),reverse_V=float(-min(g)),
        peak_A=float(max(clamp)),mJ=float(1.e3*np.trapezoid(g*clamp,t)),resistor_W=float(max(watts)),
        resistor_mJ=float(1.e3*np.trapezoid(watts,t)),node=k,peak_V=float(max(abs(z[k]))))


def check(folder):
    seed=f.base(folder)
    grid=[]
    response=[]
    for rs,limit in ([(x,0) for x in (1,1000,2200,4700,10000,22000,47000,100000,220000)]+
                     list(product((1000,2200,4700,10000),(1.6,3.,4.4)))):
        entries=[]
        for n in (438,308,340,210):
            q=hit(seed,n,rs,limit)
            grid.append(q)
            entries.append(q)
        print(rs,limit,max(q['grid_V']for q in entries),max(q['reverse_V']for q in entries),
              max(q['peak_A']for q in entries),max(q['resistor_W']for q in entries),flush=True)
        if limit not in (0,3.):continue
        for i,(cfg,pots) in enumerate(cases.df.b.settings()):
            if i>=36:break
            if cfg['channel']!='dirty':continue
            text=rewrite(f.wired(seed,**cfg,individual=pots),47,470)
            y,_,_,h=f.run(text,extra=True)
            y1,_,_,h1=f.run(protection(text,rs,limit),extra=True)
            assert np.array_equal(h,h1)
            shift=frequencies(y1['low'],y['low'],h)
            response.append(dict(rs=rs,limit=limit,index=i,delta=shift))
        print('loss',max(abs(u['delta']['100']['dB']) for u in response if u['limit']==limit and u['rs']==rs),flush=True)
    z=dict(hardware_verified=False,rows=grid,response=response,
         method='Use a resistor in series with the 470 pF treble path. Also test an optional instantaneous piecewise linear clamp between grid and cathode. No reverse conduction, stored charge, hot leakage or tube damage. Compare the nominal small signal at the buffer with the same two blocking pairs and no added wire. Treat the clamp as a sensitivity exercise only.')
    (f.OUT/'drive-guard.json').write_text(json.dumps(z,allow_nan=False)+'\n')


if __name__=='__main__':check(Path(sys.argv[1]))
