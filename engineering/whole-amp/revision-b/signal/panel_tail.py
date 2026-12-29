"""Read past the first 3 ms of the fault. Check the later pulse and track energy independently."""
from itertools import product
import json
import numpy as np
import graded as g

p=g.p


def metrics(t,v,on,w,d):
    panel=['top','tw','bt','bb','grid']
    decay=t-.001
    assert decay[-1]>.02
    sig=np.max(abs(np.vstack([v[k] for k in panel])),axis=0)
    idx=np.flatnonzero(on)[np.argmax(sig[on])]
    node=max(panel,key=lambda n:abs(v[n][idx]))
    ig=5.e-6*np.maximum(v['grid']-v['k2']+.2,0)**1.5
    return dict(finish_s=float(t[-1]),where=node,at_ms=float(decay[idx]*1000),signed_V=float(v[node][idx]),
          after3ms_V=float(max(sig[decay>=.003])),after20ms_V=float(max(sig[decay>=.020])),
          ig_A=float(max(ig[on])),ig_C=float(np.trapezoid(ig[on],t[on])))


def warm(pair,active,fault,step=200.e-6,stop=2.001):
    return g.sampled(False,pair,fault,active=active,step=step,finish=stop,extension=metrics)


def reference():
    d=p.circuit('old','Cblock',False,False)
    _,t,v=p.src.solve(d,p.PANELS,1.25e-7,.025)
    return p.harvest(v,t,.001)


def replay():
    ref=reference()
    print('680 nF reference',ref,flush=True)
    assert abs(max(z['max_abs_V'] for z in ref.values())-75.566)<.05
    old=json.loads((p.REV/'evidence/graded-panel.json').read_text())
    early={z['deck']:z for z in old['capacitors'] if not z['cold']}
    pairs=list(product((0.,1.),repeat=3))+[(.5,.5,.25),(.5,.5,1.)]
    runs=[]
    for x in pairs:
        for active in (False,True):
            for fault in p.faults(g.PICK):
                r=warm(x,active,fault)
                if fault.startswith('Cblock'):
                    r['first_window_V']=early[r['deck']]['max_abs_V']
                runs.append(r)
        print('extended',x, max(z['max_abs_V'] for z in runs),flush=True)
    assert len(runs)==100 and len(set(r['deck'] for r in runs))==100
    extremes={key:max(runs,key=fn) for key,fn in {
        'panel':lambda z:z['max_abs_V'],'grid':lambda z:z['ig_A'],'charge':lambda z:z['ig_C'],
        'feed':lambda z:z['max_feed_V'],'energy':lambda z:max(w['J'] for w in z['track'].values()),
        'power':lambda z:max(w['peak_W'] for w in z['track'].values()),
        'tail':lambda z:z['final_abs_V'],**{k:lambda z,n=k:z['pot_V'][n] for k in ('bass','treble','volume')}}.items()}
    refinements=[]
    for k,row in {a['deck']:a for a in extremes.values()}.items():
        args=(row['controls'],row['channel'],row['capacitor'])
        detail=warm(*args,step=.25e-6,stop=max(.026,min(.2,row['at_ms']*.001+.016)))
        tail=warm(*args,step=100.e-6,stop=20.001)
        refinements.append(dict(deck=k,detail=detail,tail=tail,
            delta_peak_V=abs(row['max_abs_V']-max(detail['max_abs_V'],tail['max_abs_V']))))
    worst=extremes['panel']
    print('late',worst['max_abs_V'],worst['at_ms'],worst['capacitor'],worst['controls'],worst['channel'])
    print('check',max(q['delta_peak_V'] for q in refinements),len(refinements))
    (p.REV/'evidence/panel-tail.json').write_text(json.dumps(dict(hardware_verified=False,reference=ref,
          purpose='Extend the 3 ms graded panel observation to 2 s after a 1 us, 10 ohm fault. Repeat the selected peaks with a smaller time step and a 20 s observation. Compare all five shorted capacitor cases at the same nominal rail. Integrate track energy only over the stated window.',
          rows=runs,extremes=extremes,checks=refinements),indent=1,allow_nan=False)+'\n')


if __name__=='__main__':replay()
