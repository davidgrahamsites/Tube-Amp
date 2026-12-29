"""Run one China-listed resistor set at the existing calibration. No control or waveform changes."""
from pathlib import Path
from math import sqrt
import os
import sys
import json
import resource
import solve
from solve import choice,HERE,sha,rm
from estimate import DESIGNS
from grades import SPEC,ends,tested_cg

HASH={**solve.CODES,**{p.name:sha(p) for p in (Path(__file__),HERE/'estimate.py',HERE/'grades.py',HERE/'resistors.json')}}
PARTS={'wide':(6800,22000,20000),'selected':(9100,22000,24000)}


def build(folder,design,member,grade,switch=None,cg=None,wire=None):
    fixed,rf,drift=DESIGNS[design]
    r909,r910,r911=PARTS[design]
    assert fixed==r909 and rf==r910+r911
    r4,ppm,_=SPEC[grade]
    q=choice.setting(member,cg if cg is not None else tested_cg(choice.BASE[member-1],grade),drift,.006,switch)
    cold,hot,transient,base=choice.deck(folder,member,q)
    if wire is not None:
        cold,hot,transient=wire(q,cold,hot,transient)
    corner=ends(grade,q['hz'],q['Cf_pF'],q['Cg_pF'])[q['side']]
    verify=ends('reference',q['hz'],q['Cf_pF'],q['Cg_pF'])[q['side']]
    assert all(abs(a-b)<1.e-9 for k in ('before','after')
               for a,b in zip(verify[k],base['corner'][k],strict=True))
    def grade_parts(d,selection):
        for name,r in zip(rm.PARTS,corner[selection],strict=True):
            d=rm.replace(d,name,r)
        return d
    cold=grade_parts(cold,'before')
    hot=grade_parts(hot,'after')
    transient=grade_parts(transient,'after')
    leg=base['initial_leg_ohm']*rf/rm.RF
    def replace(net,r,f):
        d=rm.replace(rm.replace(net,'RLOW1',r),'RLOW2',f)
        changes=[a.split()[0] for a,b in zip(d.splitlines(),net.splitlines(),strict=True)if a!=b]
        assert sorted(changes)==['RLOW1','RLOW2']
        return d
    for _ in range(5):
        ref=replace(cold,leg,rf)
        vrms=rm.trial.low_level_gain(ref)*.1/sqrt(2)
        if abs(vrms-rm.TARGET)<1e-6:break
        leg=rf/((1+rf/leg)*rm.TARGET/vrms-1)
    else:raise RuntimeError('Calibration failed')
    trim=leg-fixed
    assert 110.6<trim<4359.4
    side=q['side']*2-1
    final_leg=fixed*(1-side*drift)+trim*(1-side*q['allowance']['track'])
    final_rf=rf*(1+side*drift)
    ac=replace(hot,final_leg,final_rf)
    d=replace(transient,final_leg,final_rf)
    assert d==rm.trial.change(ac,'VINPUT pedal 0 DC 0 AC 1',rm.trial.signal_source('pedal',q['hz'],1.35))
    q['allowance']['fixed']=fixed
    q['allowance']['resistor']=[n*60e-6 for n in ppm]
    q['R4_ohm']=r4
    q['grade']=grade
    q['feedback_ohm']=rf
    q['R910_R911_ohm']=[r910,r911]
    fit=dict(base,corner=corner,initial_Vrms=float(vrms),initial_leg_ohm=leg,trim_ohm=trim,final_leg_ohm=final_leg,
             rf_ohm=final_rf,initial=rm.fixture_hash(ref),final=rm.fixture_hash(ac),
             transient=rm.fixture_hash(d))
    return q,fit,d


def solve_one(folder,tag,design,member,n,cycles,grade,switch=None):
    assert 1<=member<=54 and 600<=n<=2400 and 18<=cycles and n*cycles<=432000
    q,fit,d=build(folder,design,member,grade,switch)
    print('rescale.py',tag,member,n,cycles,fit['trim_ohm'],fit['transient'][:15],flush=True)
    obs=solve.measure(d,q,n,cycles)
    r=dict(name=tag,member=member,design=design,request=q,fit=fit,steps=n,cycles=cycles,inputs=HASH,
           results=obs,hardware_verified=False,release=False)
    rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    print('rescale.py done',tag,obs['levels'][0]['peak_V'],obs['levels'][-1]['peak_V'],
          obs['minimum']['margin_V'],'peak RSS',rss,flush=True)
    assert rss<350000000 and HASH['rescale.py']==sha(Path(__file__))
    (HERE/f'{tag}.json').write_text(json.dumps(r,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n')


if __name__=='__main__':
    assert __debug__ and all(os.environ.get(k)=='1'for k in
        ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'))
    folder,tag,design,member,n,cycles,grade,*extra=sys.argv[1:]
    assert tag.replace('-','').isalnum() and design in PARTS
    solve_one(Path(folder),tag,design,int(member),int(n),int(cycles),grade,*map(float,extra))
