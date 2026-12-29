"""Run a single pulse case and check winding identities throughout the time record."""
from fixture_k import *
from transformer import ratios
import json
INNER=tuple(x+'.'+n for x in ('x13a','x13ab20')for n in ('xj1.gi','xj1.di','ns1'))
NODES=('fx_return','srcp','srcn','legp','legn','ot_4','speaker','pa_core','pb_core','b_main',
       'tap_core','sec_high','nfb_node','pi_g1')+INNER

def calculate(label,ns,ref_id):
    assert ns in (5,10)
    wave,out=prepare(label)
    deck=reciprocal(wave,ref_id)
    sp.cmd('set ngbehavior=ps')
    print('solve_k.py',label,ns,'ns start',fingerprint(deck)[:12],flush=True)
    t,w=sw.run(deck,ns*1.e-9,NODES)
    assert 'incomplete' not in w,(len(t),t[-1],w.get('incomplete'))
    assert abs(t[-1]-STOP)<1.e-12 and t[0]==0
    vmax=lambda v:float(np.max(abs(v)))
    a=w['pa_core']-w['b_main']
    b=w['b_main']-w['pb_core']
    ports=(a,b,w['tap_core'],w['sec_high']-w['ot_4'])
    ref=ports[ref_id]
    err=[vmax(v-k*ref)for v,k in zip(ports,ratios(ref_id))]
    bounds={}
    for x in ('x13a','x13ab20'):
        for n in ('xj1.di','ns1'):
            v=w[x+'.xj1.gi']-w[x+'.'+n]
            bounds[x+'-'+n]=[float(min(v)),float(max(v))]
            assert max(v)<-10.0
    vals=sw.levels(t,w['fx_return'])
    lo,hi=LIMITS['20000']
    margins=[min(y-lo,hi-y) for y in vals]
    assert max(err)<1.e-7
    for name in ('srcp','srcn'):
        assert min(w[name])>=-1.e-6 and 14.999999<max(w[name])<15.000001
    z=dict(out,reference_index=ref_id,deck=fingerprint(deck),step_ns=ns,points=len(t),max_step_s=float(max(np.diff(t))),
           stop_s=float(t[-1]),winding_error_V=err,primary_error_V=vmax(a-b),gates_V=bounds,
           cycles=[14,15,16,17,18],fund_Vpk=vals,margin_V=margins,passed=bool(min(margins)>=0),
           peaks_V={n:vmax(w[n])for n in ('fx_return','ot_4','speaker','nfb_node')},
           release=False,hardware_verified=False)
    if ref_id==3:
        # Preserve the original high-reference receipt. Its own voltage error is zero by definition.
        assert z['winding_error_V'].pop()==0 and z.pop('reference_index')==3
    return z

if __name__=='__main__':
    assert __debug__ and len(sys.argv) in (4,5) and sys.argv[3] in ('--save','--check')
    k=sys.argv[1];ns=int(sys.argv[2])
    ref=int(sys.argv[4]) if len(sys.argv)==5 else 3
    item=calculate(k,ns,ref)
    p=OUT/(f'{k}-{ns}.json' if ref==3 else f'{k}-{ns}-low.json')
    if sys.argv[3]=='--save':p.write_text(json.dumps(item,indent=1,allow_nan=False)+'\n')
    else:assert read(p)==item
    print(p.name,item['points'],item['fund_Vpk'],min(item['margin_V']),flush=True)
