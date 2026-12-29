"""Screen the selected Fischer profiles and two separate passive bridge proposals."""
from pathlib import Path
import sys
import json
import baseline
import fischer_curves as profiles
import tray
import shell_model

OUT=baseline.HERE/'evidence/result.json'


def summarize(s,q):
    pair=q['pair_K_W']
    rows=s.summarize(s.tabs(pair,s.add))
    for r in rows.values():r['max_uniform_air_C']=s.board.air+s.board.goal-r['peak_C']
    return dict(**q,taps=rows,under_primary_ceilings=all(x<=y for x,y in
         zip(pair,s.targets['primary'],strict=True)))


def trial(s,style):
    cfg=s.spec['bridge_trial']
    p=tray.package(s,style)
    ideal=tray.simple(s,p)
    tables=[]
    for step in cfg['square_mesh_mm']:
        sheet=shell_model.Sheet(cfg,p,step)
        cases={}
        for h in cfg['example_external_h_W_m2K']+([18,19,32,33,34]if style=='wide'else []):
            cases[str(h)]=summarize(s,sheet.evaluate(h,.2))
        sensitivity=[]
        if style=='wide':
            for h in [12,20]:
                for extra in (0.,.5):sensitivity.append(summarize(s,sheet.evaluate(h,extra)))
        tables.append(dict(step_mm=step,models=cases,extras=sensitivity))
    rough,fine=[x['models']for x in tables]
    diff=max(abs(t['taps'][tap]['peak_C']-fine[k]['taps'][tap]['peak_C'])
             for k,t in rough.items()for tap in t['taps'])
    assert diff<.10
    return dict(fit=p,ideal=ideal,models=tables,mesh_change_K=diff)


def calculate():
    assert __debug__
    s=baseline.Source()
    paths=[*s.sources,Path(__file__),*(Path(x.__file__) for x in (baseline,profiles,tray,shell_model))]
    inputs=baseline.refs(paths)
    products=profiles.profile_runs(s)
    tests={k:trial(s,k)for k in ('compact','wide')}
    assert inputs==baseline.refs(paths)
    return dict(inputs=inputs,study='B1 +35 mA',hardware_verified=False,release=False,
          cases=len(s.rows),targets=s.targets,replay=s.verify,profiles=products,bridges=tests,
          row_102_W=dict(zip(baseline.TABS,s.watts[102].tolist(),strict=True)))


def match(x,y):
    if isinstance(x,dict):
        assert x.keys()==y.keys()
        for k,v in x.items():match(v,y[k])
    elif isinstance(x,(list,tuple)):
        for a,b in zip(x,y,strict=True):match(a,b)
    elif isinstance(x,float):assert abs(x-y)<1.e-8,(x,y)
    else:assert x==y,(x,y)


if __name__=='__main__':
    output=calculate()
    if '--save'in sys.argv:
        OUT.write_text(json.dumps(output,indent=1,sort_keys=True,allow_nan=False)+'\n')
    match(output,baseline.read(OUT))
    for k,r in output['profiles']['results'].items():
        print(k,*((p['hot'],round(p['peak_C'],4),p['over'])for p in r['increased']['board'].values()))
    for k,r in output['bridges'].items():
        print(k,'maximum mesh change K',r['mesh_change_K'])
        for h,m in r['models'][-1]['models'].items():
            print(h,[round(a,4)for a in m['pair_K_W']],round(m['taps']['120']['peak_C'],4))
