"""Apply three Ragin Cajun sensitivity models across the complete 8 ohm corner set."""
from itertools import product
from pathlib import Path
from hashlib import sha256
import sys
import json
import numpy as np

import direct_feedback as direct
import cajun_fit as fit

sf=direct.sf
pr=sf.PORT
FIELD=('peak_dB','gm_dB','pm_deg','d_min')
CABLE=(0.,2.,4.)
SOURCE=fit.E/'cajun-loads.json'
MODELS=json.loads(SOURCE.read_text())['models']


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def inputs():
    mods=(direct,sf,sf.r,pr,sf.bank,sf.p,sf.p.ac,fit,direct.norton)
    return {p.name:digest(p) for p in [Path(__file__),SOURCE,*[Path(m.__file__) for m in mods]]}


def knobs(z,j,pos,limits):
    # The three controls and fixed-tap snubber can be combined before applying the speaker.
    for pi,fb in product(*limits[:2]):
        v=pr.components(z,j,pi,fb)
        for stop,k in product(*limits[2:4]):
            pot=max(1.,25000*k*(1.-pos))
            base=pr.change(v,1,1./(stop+pot)-1./12500.)
            for ohm,nf,nh in product(*limits[4:]):
                y=1./(ohm+j*nh*1.e-9+1./(j*nf*1.e-9))
                yield (pi,fb,stop,k,ohm,nf,nh),pr.change(base,4,y)


def grouped(h,delta):
    # Update only the output, receiver and two loop measurements. Verify a full matrix below.
    gain=-delta/(1.+delta*h[0,pr.START])
    def updated(row,col):
        return h[row,col]+gain*h[row,pr.START]*h[0,col]
    probes=[dict(rx_fb=updated(5,c),vprobe=updated(6,c)) for c in (1,2)]
    return pr.ac.return_ratio(*probes,'rx_fb'),updated(0,0),updated(7,0)


def extreme(rows,key):
    pool=[r for r in rows if r[key] is not None]
    fn=max if key=='peak_dB' else min
    return fn(pool,key=lambda r:r[key]) if pool else None


def group(rows):
    return dict(count=len(rows),passed=sum(r['passed'] for r in rows),hazard=sum(r['hazard'] for r in rows),
        worst={k:extreme(rows,k) for k in FIELD},failure=next((r for r in rows if not r['passed']),None))

def trial(root,line,index,hashes):
    v,limits=sf.bounds('damper')
    dc=v[index]
    point=sf.bank.read(root,line)
    src,copper=sf.p.source(root,point)
    cands=[(w,sf.operating(d,dc)) for w,d,_ in sf.p.options(src,copper,False) if w['tap']==8]
    assert len(cands)==6
    keys=[sf.bank.key(d,sf.PPD) for _,d in cands]
    key=sha256(json.dumps([line,index,hashes,keys],sort_keys=True).encode()).hexdigest()
    path=root/f'cajun-ac-{line}-{index}.json'
    if path.exists() and (doc:=json.loads(path.read_text()))['key']==key:return doc
    rows=[]
    err=0.
    for w,d in cands:
        f,z,_,_=sf.bank.get(root,d,sf.PPD)
        j=2j*np.pi*f
        labels=list(product(MODELS,CABLE))
        delta=np.array([j*nf*1.e-9+1./fit.impedance(j,m)-1/8. for m,nf in labels])
        for pos in sf.r.KNOBS:
            for it,(params,h) in enumerate(knobs(z,j,pos,limits)):
                result=grouped(h,delta)
                for n,(m,nf) in enumerate(labels):
                    observed=tuple(y[n] for y in result)
                    if it in (0,127):
                        baseline=pr.read(pr.change(h,0,delta[n]))
                        error=max(float(max(abs(a-b)/(1.+abs(b)))) for a,b in zip(observed,baseline))
                        assert error<1.e-8
                        err=max(err,error)
                    row=sf.test(params,observed,f)
                    rows.append(dict(line_V=point['line_V'],index=index,pF=round(w['cap_pF']),tap=8,
                        presence=pos,load=m['name'],cable_nF=nf,**row))
    assert len(rows)==6*3*128*3*3
    summary=group(rows)
    doc=dict(key=key,index=index,line=line,base=dc,ports=keys,summary=summary,max_update_error=err,
             loads=[dict(model=m['name'],nF=nf,**group([r for r in rows if
                r['load']==m['name'] and r['cable_nF']==nf])) for m,nf in labels])
    print(line,index,summary['passed'],summary['count'],summary['worst']['peak_dB']['peak_dB'],
          summary['worst']['gm_dB']['gm_dB'] if summary['worst']['gm_dB'] else None,flush=True)
    path.write_text(json.dumps(doc,allow_nan=False)+'\n')
    return doc


def run(root):
    hashes=inputs()
    assert json.loads(SOURCE.read_text())['hashes']['cajun_fit.py']==hashes['cajun_fit.py']
    results=[trial(root,line,index,hashes) for line in ('220','108','242','198','120','132','235.4') for index in range(8)]
    assert len(results)==56
    out=dict(hardware_verified=False,release=False,hashes=hashes,rows=results,
        scope='Ragin Cajun nominal free-air and two fits to public magnitude data. All accepted 8 ohm tap winding trials. Same passive limits as the damper study. No enclosure, heating, large-signal or measured stability claim.',
        points_per_decade=sf.PPD,total=sum(t['summary']['count'] for t in results),
        passed=sum(t['summary']['passed'] for t in results))
    (fit.E/'cajun-ac.json').write_text(json.dumps(out,allow_nan=False,indent=1)+'\n')
    print('summary',out['passed'],out['total'],flush=True)


if __name__=='__main__':run(Path(sys.argv[1]))
