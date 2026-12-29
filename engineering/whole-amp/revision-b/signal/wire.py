"""Bound the installed cable capacitance with the buffered SEND and both input states."""
from itertools import product
from pathlib import Path
from hashlib import sha256
import json
import sys
import numpy as np
import front as f


def compare(sample,reference,hz):
    mask=hz>=100.
    db=20*np.log10(np.maximum(abs(sample[mask]),1.e-30)/abs(reference[mask]))
    assert np.isfinite(db).all()
    idx=np.argmax(abs(db))
    return dict(worst_dB=float(db[idx]),Hz=float(hz[mask][idx]),
                spot_dB=[float(np.interp(n,hz[mask],db)) for n in (100.,1000.,5000.,10000.,20000.)])


def study(seed,cfg):
    source=f.wired(seed,**cfg)
    direct=f.wired(seed,**cfg,version='native')
    orig,_,orig_hash,hz=f.run(direct)
    new,dc,h,_=f.run(source)
    block=compare(new['external_send'],orig['external_send'],hz)
    runs=[]
    for p,m in [(q,q*n) for n in (0.,.5) for q in (1,3,5,10,30,100,300)]:
        w,d,s,freq=f.run(source,p,m)
        assert abs(d['external_send']-dc['external_send'])<1e-6
        assert np.allclose(freq,hz)
        a=compare(w['external_send'],new['external_send'],freq)
        b=compare(w['external_send'],orig['external_send'],freq)
        r=compare(w['low'],orig['low'],freq)
        runs.append(dict(ground_pF=p,mutual_pF=m,netlist=s,wire=a,combined=b,low=r))
    one=[]
    for rv in sorted(f.POTS):
        w,d,s,g=f.run(source,10,5,[rv])
        one.append(dict(pot=rv,netlist=s,**compare(w['external_send'],new['external_send'],g)))
    return dict(config=cfg,unloaded=h,original=orig_hash,dc=dc,one=one,block=block,cases=runs)


def refine(seed,cases):
    result=[]
    for p,m in sorted({(y['ground_pF'],y['mutual_pF']) for y in cases[0]['cases']}):
        table=[(x['config'],y) for x in cases for y in x['cases'] if y['ground_pF']==p and y['mutual_pF']==m]
        cfg,high=max(table,key=lambda x:abs(x[1]['combined']['worst_dB']))
        base=f.wired(seed,**cfg,version='native')
        trial=f.wired(seed,**cfg)
        w,_,a,g=f.run(trial,p,m,steps=2001)
        v,_,b,h=f.run(base,steps=2001)
        z=compare(w['external_send'],v['external_send'],g)
        result.append(dict(ground_pF=p,mutual_pF=m,cfg=cfg,
            wire_pass=sum(abs(x['wire']['worst_dB'])<=1. for _,x in table),
            combined_pass=sum(abs(x['combined']['worst_dB'])<=1. for _,x in table),
            worst_wire_dB=max(abs(x['wire']['worst_dB']) for _,x in table),
            worst_total_dB=abs(high['combined']['worst_dB']),refined=z,
            delta_dB=abs(abs(high['combined']['worst_dB'])-abs(z['worst_dB']))))
    return result


def run(folder):
    data=f.ARCHIVE
    assert sum(not row['within_1db_over_100_to_20000'] for row in data['loaded_cases'])==273
    seed=f.base(folder)
    configs=[x['config'] for x in data['baselines']]
    assert len(configs)==36
    check=f.network(3.,1.5)
    expected=f.cables.build(configs[0],3.,1.5)[1]
    assert check.splitlines()==expected
    cases=[]
    for index,cfg in enumerate(configs):
        q=study(seed,cfg)
        cases.append(q)
        if index%4==0:print('panel wiring',index,flush=True)
    groups=refine(seed,cases)
    rank={rv:max(abs(z['worst_dB']) for q in cases for z in q['one'] if z['pot']==rv) for rv in f.POTS}
    totals={key:sum(abs(z[key]['worst_dB'])>1. for row in cases for z in row['cases']) for key in ('wire','combined','low')}
    print(totals,rank)
    print([(g['ground_pF'],g['mutual_pF'],g['combined_pass'],round(g['worst_total_dB'],4)) for g in groups])
    (f.OUT/'cable.json').write_text(json.dumps(dict(hardware_verified=False,
       method='Read all 36 HI-003 control settings. Use 20 kohms and 470 pF at J1, two divided SEND inputs, the normal K2 contacts, both ideal U900 buffers and U901 including the OPA134 model. Use a 10 kohm and 2 nF load on J3. Hold B_EARLY and B_PRE at 237.11 and 267.11 V. Compare the dual 220 nF block, then wire change alone and total change against the unmodified clean stage. Compare 100 Hz to 20 kHz and refine the largest combined change in every capacitance group on a 10 Hz grid. No measured cable geometry.',
       original_sha256=sha256(f.RAW.read_bytes()).hexdigest(),settings=len(cases),archived_misses=273,new_misses=totals,one_at_10_5_pF=rank,
       cap_groups=groups,rows=cases),allow_nan=False,indent=1)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]))
