"""Keep the final T05-A nominal fit fixed over measured geometry and over the outer limits."""
from pathlib import Path
import foil
from foil import e,g,HERE,LIMITS,MAXIMUM,K,PULSED
import json
import sys

NOMINAL=(.00274470,.00313111)
THIN=(.00405380,.00458563)
WIDE=(.00199777,.00229441)
LOWER=(.0042,.0054)
UPPER=(0.,0.)
CONDITIONS={'nominal':NOMINAL,'thin':THIN,'wide':WIDE,'zero':UPPER,'full':LOWER}


def fixed(i,grade,cg,pair):
    cal,post,g0,g1,factor,sign=foil.base(i,grade,cg)
    correction=foil.loaded(i,True,NOMINAL[0]/K,NOMINAL[1]/K)
    scale=1 if i==0 else 1/K
    effect=foil.loaded(i,False,pair[0]*scale,pair[1]*scale)
    trim=46000/(g0/(cal*correction)-1)-9100
    assert 110.6<trim<4359.4
    active=9100*(1-sign*.0006)+trim*(1-sign*.006)
    rf=46000*(1+sign*.0006)
    ratio=factor*post*effect*(1+rf/active)/g1
    ref=foil.RAW[i]['level']['fundamental_Vpk']
    peak=ref*ratio
    held=(MAXIMUM if i else ref*PULSED)*ratio
    return dict(cg=cg,trim_ohm=trim,ratio=ratio,calibration=correction,loaded=effect,
            cycle_18_V=peak,stress_V=held,margin_V=sign*(LIMITS[i]-held))


def grade_run(key):
    def assess(cg):
        return min(fixed(0,key,cg,LOWER)['margin_V'],fixed(1,key,cg,UPPER)['margin_V'])
    grid=[(assess(j/100),j/100)for j in range(77900,78601)]
    best,cg=max(grid)
    ok=[c for guard,c in grid if guard>0]
    trials={}
    for target in sorted({cg,783.75,784.}):
        rows={name:[fixed(i,key,target,w)for i in (0,1)]for name,w in CONDITIONS.items()}
        for i in (0,1):
            assert all(z[i]['trim_ohm']==rows['nominal'][i]['trim_ohm']for z in rows.values())
            limiting=rows['full'if not i else 'zero'][i]['margin_V']
            assert all(z[i]['margin_V']>=limiting for z in rows.values())
        trials[str(target)]=rows
    return dict(optimal=cg,guard_V=best,centers_pF=[min(ok),max(ok)]if ok else None,trials=trials)


def snapshot():
    x={key:grade_run(key)for key in ('two','three')}
    assert x['two']['guard_V']<0<x['three']['guard_V']and x['three']['optimal']==784.
    return dict(inputs={p.name:e.sha(p)for p in (Path(__file__),HERE/'foil.py',HERE/'foil.json')},
            paths_at_80C_ohm={k:list(v)for k,v in CONDITIONS.items()},grades=x,hardware_verified=False,release=False)


if __name__=='__main__':
    data=snapshot()
    p=HERE/'bracket.json'
    if '--save'in sys.argv:
        p.write_text(json.dumps(data,indent=1,allow_nan=False)+'\n')
    assert e.read(p)==data
    for key,z in data['grades'].items():
        print(key,z['optimal'],z['guard_V'],z['centers_pF'])
        for k,y in z['trials'][str(z['optimal'])].items():
            print(k,*(round(x['margin_V']*1000,4) for x in y))
