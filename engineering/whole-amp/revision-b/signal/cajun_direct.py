"""Check the Ragin Cajun trial with direct AC solutions at independent corners."""
import json
from pathlib import Path
import sys
from hashlib import sha256
import numpy as np

import cajun_ac as ca
from cajun_ac import fit,sf,direct,pr

MODELS={m['name']:m for m in ca.MODELS}


def speaker(d,m,cable):
    items=[]
    last='moving'
    if m['series_H']:
        items.append(f"Lvoice spool moving {m['series_H']}")
        last='spool'
    for n,b in enumerate(m['branches']):
        items.extend([f"Rcoil{n} {last} coil_{n} {b['R_ohm']}",f"Lcoil{n} {last} coil_{n} {b['L_H']}"])
        last='coil_'+str(n)
    items.extend([f'Rmotion moving 0 {fit.RM}',f'Lmotion moving 0 {fit.LM}',f'Cmotion moving 0 {fit.CM}'])
    if cable:items.append(f'Ccable speaker 0 {cable}n')
    return direct.ac.append_elements(direct.ac.change(d,'RLOAD SPEAKER 0 8',f'Rvoice SPEAKER {last} {fit.RE}'),items)


def check(root,q,ppd=960):
    # Start from the literal amplifier, retaining the load connection and injection poles.
    line=str(q['line_V'])
    base=sf.bounds('damper')[0][q['index']]
    d,rx=direct.physical(root,line,base,dict(q,load='rated'))
    d=speaker(d,MODELS[q['load']],q['cable_nF'])
    k=dict(line=line,point=q,fixture=sf.p.fixture_hash(d),density=ppd,files=ca.inputs(),
           check=ca.digest(Path(__file__)))
    label=sha256(json.dumps(k,sort_keys=True).encode()).hexdigest()
    path=root/('cajun-check-'+label[:18]+'.json')
    if path.exists() and (cache:=json.loads(path.read_text()))['key']==k:return cache
    f,raw,delta,bridge=direct.direct(root,d,rx,base['R31_ohm'],ppd)
    def measure(step):
        return sf.test(q['theta'],[y[::step] for y in raw],f[::step])
    assert ppd%120==0
    fine,match=measure(1),measure(ppd//120)
    diffs={k:match[k]-q[k] for k in direct.FIELDS if q[k] is not None}
    diffs['points']=max(abs(x-y) for x,y in zip(match['points_dB'],q['points_dB']))
    err=max(abs(t) for t in diffs.values())
    assert all((match[k] is None)==(q[k] is None) for k in direct.FIELDS)
    print('direct',line,q['load'],q['cable_nF'],fine['peak_dB'],fine['gm_dB'],err,flush=True)
    assert err<.01,(q,match)
    row=dict(key=k,dense=fine,half=measure(2),delta_DC_V=delta,receiver=bridge,
             coarse=match,differences=diffs,max_error=err)
    path.write_text(json.dumps(row,allow_nan=False))
    return row


def run(root,first=False):
    if first:
        rows=[json.loads((root/'cajun-ac-220-0.json').read_text())]
    else:
        trace=json.loads((fit.E/'cajun-ac.json').read_text())
        assert trace['hashes']==ca.inputs() and len(trace['rows'])==56
        rows=trace['rows']
    lines=[]
    for label in MODELS:
        tests=[q for row in rows for q in row['loads'] if q['model']==label]
        for key in (['peak_dB'] if first else list(ca.FIELD)):
            samples=[a['worst'][key] for a in tests if a['worst'][key]]
            if not samples:continue
            q=ca.extreme(samples,key)
            lines.append(dict(metric=key,**check(root,q)))
    if not first:
        output=dict(release=False,hardware_verified=False,readings=lines,source=ca.digest(fit.E/'cajun-ac.json'))
        (fit.E/'cajun-direct.json').write_text(json.dumps(output,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]),len(sys.argv)>2)
