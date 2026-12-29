"""Calculate the pad and fin option only. Never change the current tray or board."""
import json
from pathlib import Path
import sys
import numpy as np
import baseline
import calculate
import hybrid
import shell_model
import tip_geometry
import tray

PLAN=baseline.HERE/'tip-trial.json'
OUTPUT=baseline.HERE/'evidence/passive.json'


def solve(s,base,plan,case,step):
    cfg=s.spec['bridge_trial']
    pkg,patches=tip_geometry.geometry(s,plan,case.get('width_factor',1.))
    _,rear,roof=pkg['outer_xyz_mm']
    blind=case.get('blocked',False)
    def exposed(p):
        if blind:return (p[:,1]!=rear)&(p[:,2]!=roof)
        return np.ones(len(p))
    sheet=shell_model.Sheet(cfg,pkg,step,patches,exposed)
    r=sheet.evaluate(case['h'],case['extra'])
    fins=base['profiles']['results']['vertical']['pair_K_W']
    path=hybrid.Paths(s,r['pair_K_W'],fins,case.get('tab',s.add))
    return dict(wall=r,area_m2=float(sheet.air.sum()),fin_K_W=fins,
        tab_addition_K_W=path.tab,minimum_for_97=path.threshold(),
        minimum_for_primary=path.threshold('primary'),
        minimum_for_lower=path.threshold('lower_coupling'),
        points=[path.point(x)for x in plan['fin_effectiveness']])


def run():
    assert __debug__
    s=baseline.Source()
    base=baseline.read(calculate.OUT)
    for k,v in base['inputs'].items():assert baseline.digest(baseline.W.parents[1]/k)==v,k
    scripts=[Path(__file__),PLAN,calculate.OUT,Path(hybrid.__file__),Path(tip_geometry.__file__)]
    inputs=baseline.refs(scripts)
    plan=baseline.read(PLAN)
    trials={}
    for tag,case in plan['cases'].items():
        geometry=tip_geometry.geometry(s,plan,case.get('width_factor',1.))[0]
        rough,fine=[solve(s,base,plan,case,t)for t in s.spec['bridge_trial']['square_mesh_mm']]
        err=max(abs(x['taps'][tap]['peak_C']-y['taps'][tap]['peak_C'])
            for x,y in zip(rough['points'],fine['points'],strict=True)for tap in ('120','220'))
        assert err<.1
        trials[tag]=dict(config=case,geometry=geometry,coarse=rough,fine=fine,mesh_change_K=err)
    assert inputs==baseline.refs(scripts)
    return dict(inputs=inputs,hardware_verified=False,release=False,temperature_C=s.board.air,
        goal_C=s.board.goal,rows=len(s.rows),increment_mA=35,trials=trials)


if __name__=='__main__':
    d=run()
    if '--save'in sys.argv:OUTPUT.write_text(json.dumps(d,indent=1,sort_keys=True,allow_nan=False)+'\n')
    calculate.match(d,baseline.read(OUTPUT))
    for tag,test in d['trials'].items():
        fine=test['fine']
        print(tag,'mesh',round(test['mesh_change_K'],4),'minimum retained fractions',
            *[round(x,4)if x is not None else '-'for x in (fine['minimum_for_97'],
              fine['minimum_for_primary'],fine['minimum_for_lower'])],
            'peaks',*[round(x['taps']['120']['peak_C'],2)for x in fine['points']])
