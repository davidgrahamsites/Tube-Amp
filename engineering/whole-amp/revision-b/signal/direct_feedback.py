"""Recheck the limiting analytical port cases with literal parts in the amplifier and the measured receiver equivalent."""
import sys
import json
from pathlib import Path
from hashlib import sha256
import numpy as np
import sweep_feedback as sf
import norton

ac=sf.p.ac
FIELDS=('peak_dB','gm_dB','pm_deg','d_min','from_return_peak_dB')
DENSE=960


def critical(root,tag,line):
    records=[]
    for i in range(8):
        q=root/f'expanded-{tag}-{line}-{i}-120.json'
        part=json.loads(q.read_text())
        assert part['grid']==120 and part['base']==sf.bounds(tag)[0][i]
        assert part['limits']==[list(x) for x in sf.bounds(tag)[1]]
        assert part['score']['cases']==20736 and part['line_V']==float(line)
        records.append(part)
    return records


def worst(records,field):
    extreme=max if field in ('peak_dB','from_return_peak_dB') else min
    idx,q=extreme(((i,u['critical'][field][0]) for i,u in enumerate(records)),key=lambda v:v[1][field])
    data=records[idx]
    return idx,data['base'],q,data['key']


def physical(root,line,v,q):
    pt=sf.bank.read(root,line)
    d,c=sf.p.source(root,pt)
    pick=[w for w in sf.p.FITS if w['tap']==q['tap'] and round(w['cap_pF'])==q['pF']]
    assert len(pick)==1
    src=ac.with_winding(d,pick[0],c)
    src=sf.operating(src,v,physical=True)
    src,rx=norton.split(src)
    pic,fb,stop,k,res,cap,lead=q['theta']
    pot=max(1.,25000.*k*(1.-q['presence']))
    src=sf.p.direct(src,q['tap'],q['presence'],q['load'],pic,fb,(res,cap))
    # The DC measurement sees the actual resistors. The link and the damper
    # remain on the low-impedance side of the later injection.
    src=ac.winding_element(src,'RV9A',pot)
    assert 'RV9A PRES_TOP 0 ' in src
    orig=next(x for x in src.splitlines() if x.startswith('RV9A PRES_TOP 0 '))
    src=ac.change(src,orig,f'RV9A pres_w 0 {pot}\nR150 PRES_TOP pres_w {stop}')
    if lead:
        assert src.count('Rsnub OT_4 snub ')==1
        src=src.replace('Rsnub OT_4 snub ',f'Llead OT_4 via {lead}n\nRsnub via snub ')
    return src,rx


def direct(root,deck,rx,value,ppd):
    # Resolve the amplifier directly for each complete RLC load. Reuse the
    # tested receiver as a one-port to avoid its shared DC convergence issue.
    f,y,drive,v,u,bridge=norton.equivalent(root,rx,ppd)
    nodes=ac.NODES+['mix_out','rx_fb']
    split=ac.change(deck,f'R31 OT_4 NFB_NODE {value}',f'R31 rx_fb NFB_NODE {value}')
    assert split.count('CFB OT_4 ')==1
    split=split.replace('CFB OT_4 ','CFB rx_fb ')
    zero=ac.change(split,'Idry 0 MIX_OUT DC 0 AC 1','Idry 0 MIX_OUT DC 0 AC 0')
    # Keep the wire intact at DC. Inject one ampere at MIX_OUT for its impedance.
    test=ac.append_elements(split,['VPROBE rx_fb ot_4 DC 0 AC 0'])
    f0,m,op=norton.run(test,nodes,['vprobe'],ppd)
    assert np.array_equal(f0,f)
    z=m['mix_out']
    closed=drive/(1+y*z)
    speaker=m['speaker']*closed
    fx=v+u*closed*z
    shots={}
    shifts=[]
    for mode,test in ac.injections(zero,'rx_fb','ot_4').items():
        freq,t,bias=norton.run(test,nodes,['vprobe'],ppd)
        assert np.array_equal(f,freq)
        a=-y*t['mix_out']/(1+y*z)
        shots[mode]={n:t[n]+m[n]*a for n in ('rx_fb','vprobe')}
        shifts.extend(abs(bias[key]-op[key]) for key in nodes)
    assert max(shifts)<1e-5
    ratio=ac.return_ratio(shots['voltage'],shots['current'],'rx_fb')
    assert np.isfinite(ratio).all() and len(f)==8*ppd+1
    return f,(ratio,speaker,fx),float(max(shifts)),bridge


def validate(root,tag,line,field,ppd=DENSE):
    assert ppd%120==0 and ppd>=240
    index,v,q,digest=worst(critical(root,tag,line),field)
    deck,rx=physical(root,line,v,q)
    trace=sha256()
    for p in (__file__,sf.__file__,ac.__file__,sf.r.__file__,norton.__file__):
        trace.update(Path(p).read_bytes())
    trace.update((sf.p.fixture_hash(deck)+sf.p.fixture_hash(rx)+digest+str(ppd)).encode())
    out=root/f'direct-{line}-{tag}-{field}-{ppd}.json'
    if out.is_file():
        rec=json.loads(out.read_text())
        if rec['key']==trace.hexdigest():return rec
    print('direct',line,tag,field,index,q['tap'],q['load'],q['theta'],flush=True)
    f,raw,delta,bridge=direct(root,deck,rx,v['R31_ohm'],ppd)
    def measure(step):
        return sf.test(q['theta'],[y[::step] for y in raw],f[::step])
    fine=measure(1)
    half=measure(2)
    ref=measure(ppd//120)
    diffs={k:ref[k]-q[k] for k in FIELDS if q[k] is not None}
    diffs['response_max']=float(max(abs(x-y) for x,y in zip(q['points_dB'],ref['points_dB'])))
    error=max(abs(x) for x in diffs.values())
    print('match',line,field,error,diffs,'fine',fine['peak_dB'],fine['pm_deg'],fine['gm_dB'],flush=True)
    assert all((q[k] is None)==(ref[k] is None) for k in FIELDS)
    assert error<.01,(q,ref)
    z=dict(key=trace.hexdigest(),receiver=bridge,base=v,index=index,source_key=digest,original=q,delta_DC_V=delta,
        tag=tag,objective=field,points_per_decade=ppd,deck=sf.p.fixture_hash(deck),matched=ref,differences=diffs,half=half,dense=fine)
    out.write_text(json.dumps(z,allow_nan=False)+'\n')
    return z


if __name__=='__main__':
    root=Path(sys.argv[1])
    for token in sys.argv[2:]:
        tag,line,*fields=token.split(':')
        for field in fields or FIELDS[:4]:
            validate(root,tag,line,field)
