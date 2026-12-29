"""Rebuild the full cabinet fit and test known failures. No KiCad writes."""
from copy import deepcopy
import argparse,json
from sources import HERE,E,FILES,inputs,read,digest
from assembly import arrange,boxes,independent,rotate
from geometry import closest
import speaker,service,top_checks,mounts,component_fit,panel_clearance
import fuses,power_bay,raceways,charge_fit,coverage_map,bonds,heater_run


def failures(cfg,plan,data,terminal):
    trial=deepcopy(plan)
    trial['pieces']['S52']=[[137,8,232,157,90,262]]
    lost=rotate(trial,cfg['speaker'])['hits']
    assert lost['S52.0/Driver']<5
    case=rotate(plan,cfg['comparison_10'])
    assert len(case['hits'])>0
    steps=service.translated(plan['pieces']['kt2'],[[0,170,0]])
    from assembly import apart
    obstruction=apart(steps,plan['pieces']['FX'])
    assert obstruction<5
    wider=independent(plan,extra=1.5)
    denied={k:v for k,v in wider.items()if v<5-1e-7}
    assert denied
    # A missing part classification or a shifted mounting site must fail closed.
    missing=deepcopy(plan)
    del missing['boards']['Power']['ports']['J1105']
    def reject(action):
        try:
            action()
        except (AssertionError,KeyError,ValueError):
            return True
        raise AssertionError('Accepted a known bad control')
    rejected=reject(lambda:coverage_map.inventory(missing,data))
    bad=deepcopy(plan)
    bad['pieces']['kt1']=[bad['pieces']['T1'][0]]
    assert independent(bad)['T1/kt1']<0
    return dict(no_port=rejected,overlap_checked=True,smaller_driver_gap=lost,straight_reed_gap=obstruction,
                allowance_1p5_conflicts=denied,comparison_10=case)

def calculate():
    cfg=read(HERE/'layout.json')
    paths=read(HERE/'trunks.json')
    data=inputs()
    p=arrange(cfg,data)
    gaps=independent(p)
    minimum=closest(gaps)
    assert minimum[1]>=5-1e-7
    n=len(boxes(p))
    driver=rotate(p,cfg['speaker'])
    assert not driver['hits'] and driver['count']==14*n
    terminal=driver['terminal_bound']
    moves=service.order(p,cfg,terminal)
    assert not moves['blocked'] and moves['paths']==len(p['boxes'])-1
    assert moves['cross_checks']==moves['paths']*(moves['paths']-1)//2
    ring=speaker.adapter(cfg['speaker'],data['cabinet']['cabinet']['user_measurements'])
    panel=top_checks.panel(p,cfg,data)
    stock=coverage_map.inventory(p,data)
    open_items=coverage_map.open_items(p,stock['rows'])
    results=dict(shell=p['size'],groups=len(p['boxes']),solids=n,checks=len(gaps),
                 minimum=minimum,near={k:v for k,v in gaps.items()if v<7.01},
                 source={k:digest(v) for k,v in FILES.items()},
                 design={k:digest(HERE/k)for k in ['layout.json','trunks.json']},
                 speaker=driver,adapter=ring,service=moves,
                 unselected=open_items, inventory={k:v for k,v in stock.items() if k!='rows'},
                 panel=panel_clearance.face(p,cfg),
                 top=top_checks.check(p,cfg,data),pilot=panel_clearance.lamp(p,cfg,panel),
                 components=component_fit.check(p,data),charge=charge_fit.check(p),
                 axes=mounts.check(p,data),inlet=fuses.check(p),
                 supply=power_bay.check(cfg,p,data,moves),
                 trunks=raceways.check(cfg,p,terminal,paths),
                 bonds=bonds.check(cfg,p,terminal,paths),
                 heater=heater_run.check(p,cfg,terminal,paths),
                 controls=failures(cfg,p,data,terminal),wired=False,hardware=False,release=False)
    return results,stock

def to_json(value):
    if isinstance(value,dict):
        return {str(k):to_json(v)for k,v in value.items()}
    if isinstance(value,(list,tuple)):
        return [to_json(v)for v in value]
    return value


def save(path,value,replace):
    s=json.dumps(to_json(value),indent=1,sort_keys=True,allow_nan=False,ensure_ascii=False)+'\n'
    if replace:path.write_text(s)
    assert path.read_text()==s,path.name


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable Python checks')
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--save',action='store_true')
    args=cli.parse_args()
    result,parts=calculate()
    save(E/'uses.json',parts,args.save)
    save(E/'fit.json',result,args.save)
    print(result['groups'],result['solids'],result['checks'],result['minimum'],
          result['speaker']['count'],result['service']['cross_checks'],parts['uses'])
