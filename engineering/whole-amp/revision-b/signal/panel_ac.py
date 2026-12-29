"""Check audible response change for clean panel options. Hold the tube and the original load in circuit."""
from pathlib import Path
from itertools import product
import json
import numpy as np
import panel as p

A=p.ac
REF=json.loads((p.HI/'results/clean-tone-feed.json').read_text())


def changed(setting,name,scale=1.,parasitic=0.):
    d=A.circuit(setting,True,p.LIVE)
    common=p.CHOICES[name][0]
    start=d.index('Cblock CL_P1')
    end=d.index('.end',start)
    c=common*scale
    if name.startswith('dual'):
        extra=f"""CblockA CL_P1 middle {c}n
CblockB middle tone_feed {c}n
Rtop CL_P1 middle 22meg
Rbot middle 0 22meg
Rbleed tone_feed 0 10meg
Clead middle 0 {max(.001,parasitic)}p
"""
    else:extra=f'Cblock CL_P1 tone_feed {c}n\nRbleed tone_feed 0 10meg\n'
    return d[:start]+extra+d[end:]


def sweep(d):
    sp=A.sp
    sp.load(d)
    try:
        sp.cmd('ac dec 100 20 20000')
        f=np.real(sp.vector('frequency'))
        h=np.array(sp.vector('v(clean_out)'))
        f=np.array(f)
        assert len(f)==301 and np.isfinite(h).all()
        return f,h
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')


def pick(f,change,start,end):
    ids=np.flatnonzero((f>=start*.999999)&(f<=end*1.000001))
    idx=ids[np.argmax(abs(change[ids]))]
    return dict(hz=float(f[idx]),dB=float(change[idx]))


def compare():
    old=[]
    for case,setting in A.SETTINGS.items():
        _,h=A.response(A.circuit(setting,False,p.LIVE))
        _,k=A.response(A.circuit(setting,True,p.LIVE))
        old.extend(abs(20*np.log10(abs(k[z]/h[z]))) for z in h)
    assert abs(max(old)-REF['largest_sample_change_dB'])<1.e-6
    names=['old','47','100','220','dual180','dual220','dual270','dual330','dual390','dual470','dual680']
    rows=[]
    for setting in product((0.,.5,1.),(0.,.5,1.),(.25,1.)):
        f,h=sweep(A.circuit(setting,False,p.LIVE))
        for n in names:
            for scale,pf in ((1.,0.),(.95,0.),(.95,10.),(1.05,10.)):
                g,x=sweep(changed(setting,n,scale,pf))
                assert np.allclose(f,g)
                change=20*np.log10(abs(x/h))
                rows.append(dict(variant=n,treble=setting[0],bass=setting[1],volume=setting[2],scale=scale,extra_pF=pf,
                      curve={str(m):pick(f,change,m,20000) for m in (20,40,65,80,100)},
                      **{str(m):float(np.interp(np.log(m),np.log(f),change)) for m in (43.65,65.41,82.41,440,1000,5000,10000,20000)}))
    summary={}
    for n in names:
        selected=[q for q in rows if q['variant']==n]
        summary[n]={str(m):max(abs(t['curve'][str(m)]['dB']) for t in selected) for m in (20,40,65,80,100)}
        print(n,[round(v,4) for v in summary[n].values()],flush=True)
    return dict(previous_max_abs_dB=max(old),peak_by_lower_edge_dB=summary,total=len(rows),samples_per_curve=len(f),rows=rows)


if __name__=='__main__':
    result=compare()
    result.update(hardware_verified=False,method='Use both V1 triodes and the clean SEND load. Compare the original and trial circuits independently at each setting. Include the same worst change in common capacitance on both series parts. The midpoint shunt capacitance applies only to the split feed. Record the worst magnitude change over each band and selected point samples.')
    (p.REV/'evidence/panel-response.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
