"""Test intermediate Presence settings and speaker-cable capacitance at the critical corners."""
import json
from pathlib import Path
import sys
from hashlib import sha256
import numpy as np
import direct_feedback as df

sf=df.sf
PORT=sf.PORT
F=tuple(df.FIELDS[:4])
CABLE=[0.,.5,1.,1.5,2.,2.5,3.,4.]
PPD=960
POT=32


def measurement(deck,root,line,field,out):
    row=out['original']
    v=out['base']
    point=sf.bank.read(root,line)
    source,copper=sf.p.source(root,point)
    winding=[w for w in sf.p.FITS if w['tap']==row['tap'] and round(w['cap_pF'])==row['pF']]
    assert len(winding)==1
    d=sf.operating(sf.p.ac.with_winding(source,winding[0],copper),v)
    raw=sf.bank.key(d,PPD)
    # The physical circuit rows used literal series, feedback and snubber elements.
    assert out['objective']==field and out['tag']=='damper' and out['points_per_decade']==PPD
    assert out['base']==sf.bounds('damper')[0][out['index']]
    qp=row['theta']
    cache=root/('knob-'+line+'-'+field+'.json')
    identity=sha256(Path(__file__).read_bytes()+Path(sf.__file__).read_bytes()+
                    Path(sf.r.__file__).read_bytes()+deck.read_bytes()+raw.encode()).hexdigest()
    if cache.exists():
        check=json.loads(cache.read_text())
        if check['key']==identity:return check
    f,z,dc,delta=sf.bank.get(root,d,PPD,create=True)
    assert len(f)==8*PPD+1 and row['load'] in ('rising_cable','speaker_100000')
    pi,fb,stop,k,res,cap,lead=qp
    j=2j*np.pi*f
    h=PORT.components(z,j,pi,fb)
    fixed=PORT.change(h,4,1./(res+j*lead*1.e-9+1./(j*cap*1.e-9)))
    reference=row['load']
    probe=PORT.load_change(j,row['tap'],reference)
    trace=[]
    def cable(c):return PORT.change(fixed,0,probe+j*((c-2.)*1.e-9))
    def run(c,pot,before):
        measured=PORT.change(before,1,1./(stop+max(1.,25000*k*(1.-pot)))-1./12500)
        r=sf.test(qp,PORT.read(measured),f)
        return dict(cable_nF=c,presence=pot,**{key:r[key] for key in (*F,'peak_Hz','hazard','passed','from_return_peak_dB')})
    check=run(2.,row['presence'],cable(2.))
    error={q:check[q]-out['dense'][q] for q in F if check[q] is not None}
    assert all((check[q] is None)==(out['dense'][q] is None) for q in F)
    assert max(map(abs,error.values()))<.01,error
    for c in CABLE:
        port=cable(c)
        vals=[run(c,i/POT,port) for i in range(POT+1)]
        trace.extend(vals)
    assert len(trace)==264
    limits=[]
    for c in CABLE:
        trials=[t for t in trace if t['cable_nF']==c]
        stats={}
        for key in F:
            candidates=[t for t in trials if t[key] is not None]
            if candidates:
                opt=(max if key=='peak_dB' else min)(candidates,key=lambda x:x[key])
                stats[key]=[opt[key],opt['presence'],opt['peak_Hz'] if key=='peak_dB' else None]
        limits.append(dict(cable_nF=c,pass_count=sum(t['passed'] for t in trials),
                  hazard=sum(t['hazard'] for t in trials),extrema=stats))
    result=dict(key=identity,basis=raw,physical=out['key'],line=line,objective=field,
        base=v,original=row,anchor_difference=error,limits=limits,step_count=POT,
        checks=len(trace),port_dc_delta_V=delta,points_per_decade=PPD)
    print('inside',line,field,[(r['cable_nF'],r['pass_count'],round(r['extrema']['peak_dB'][0],5)) for r in limits],flush=True)
    cache.write_text(json.dumps(result,allow_nan=False))
    return result


def run(root,lines):
    results=[]
    for line in lines or sf.LINES:
        for field in F:
            name=root/f'direct-{line}-damper-{field}-{PPD}.json'
            results.append(measurement(name,root,line,field,json.loads(name.read_text())))
    if not lines:
        assert len(results)==28
        out=dict(release=False,hardware_verified=False,rows=results,spacing_per_decade=PPD,
            method='Use the 28 selected corners. Match each against the direct 2 nF connection. Replace the cable only. Sweep 33 Presence settings including both stops. The 2.5, 3 and 4 nF values are extra stress cases.',
            hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in (Path(__file__),Path(sf.__file__),
                 Path(df.__file__),Path(sf.r.__file__),Path(sf.bank.__file__),Path(PORT.__file__))})
        (sf.p.m.OUT/'feedback-presence.json').write_text(json.dumps(out,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]),sys.argv[2:])
