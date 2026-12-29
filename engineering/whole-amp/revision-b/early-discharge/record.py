"""Recompute the bounded R17 study. No device, network, simulation or CAD calls."""
import json
import sys
from itertools import product

import decay
from resistors import compare
import sources as src

D=src.D
FLOOR=src.base.FLOOR
OLD=src.base.rl.old
B=OLD.REF+OLD.RERR+OLD.LOW*(1+OLD.RTOL)*OLD.LEAK
S=2/((OLD.HIGH+OLD.LOW)*(1-OLD.RTOL))
ARMS=src.base.PAIRS['preamp'][3][0]
C=(120e-6,60e-6)
STARTS=((300.,300.),(270.,240.),(300.,0.),(0.,300.))


def load(path=0,missing=None,scale=1):
    return (sum(1/r for n,r in enumerate(ARMS)if n!=missing)+(1/path if path else 0))/scale


def replay(j):
    errors=[]
    failed=0
    for row in j['records']:
        cap=tuple(x*1e-6 for x in row['capacitors_uF'])
        a=row['r_scale']
        link=None if row['condition']=='open link' else 1e4*a
        g=load(j['credit_ohm'][row['path']],0 if row['condition']=='open 0.0' else None,a)
        m=decay.solve(cap,row['assumed_start_V'],g,link,(S,S),B)
        for values,key in [(m.end,'final_V'),(m.state(4.),'at_four_seconds_V'),
                          ([1/r for r in m.rate],'pole_seconds')]:
            errors.extend(abs(x-y)for x,y in zip(values,row[key],strict=True))
        bound=m.bound(FLOOR)
        if bound is None:
            assert row['model_envelope_s'] is None and not link
            failed+=1
        else:
            errors.append(abs(bound-row['model_envelope_s']))
    assert len(j['records'])==96 and failed==32 and max(errors)<1e-9
    return dict(replayed=96,unbounded=failed,max_abs_error_V_or_s=max(errors))


def credited(g,link,initial=STARTS[0]):
    m=decay.solve(C,initial,g,link,(S,S),B)
    return dict(at_4s_V=m.state(4.),final_V=m.end,envelope_s=m.bound(FLOOR))


def tables(design,paths):
    # Electrical equivalents. An open in any backup part gives the same series-path failure.
    nominal={'standard':1e4,'quartet_open':2e4,'quartet_short':2e4/3}
    for name,trial in design['options'].items():
        nominal[name+'_open_backup']=trial['backup_open_ohm']
        for fault,row in trial['faults'].items():
            nominal[name+'_'+fault]=row['total_ohm']
            nominal[name+'_R17_open_'+fault]=row['backup_ohm']
    # Collapse numerically equivalent parallel combinations before formatting the map key.
    nominal={key:round(value,7) for key,value in nominal.items()}
    rows={}
    for link in sorted(set(nominal.values())):
        key=format(link,'.7f')
        rows[key]=dict(tags=[k for k,v in nominal.items()if v==link],
                       upper=decay.enclosure(load(0,0,1.05),link*1.05,S,B,FLOOR),
                       full_pickups=credited(load(0,0,1.05),link*1.05))
    assert len(nominal)==sum(len(row['tags'])for row in rows.values())
    data={}
    for path,r in paths.items():
        data[path]={}
        for tag,g in [('all',load(r,None,1.05)),('no_preload',load(r,0,1.05))]:
            data[path][tag]={name:credited(g,b) for name,b in
              [('standard',10500.),('stranded',None),('two',2.1e6),('mixed',2.47e6*1.05),
               ('equal680',2.04e6*1.05),('equal750',2.25e6*1.05),('equal1M',3.15e6)]}
    return dict(links=rows,high_charge=data)


def adverse():
    b=3.15e6
    g=load(0,0,1.05)
    J=B*S
    result=dict(constant_max_link_ohm=FLOOR/J-2/g,
           source_max_link_ohm=(FLOOR*(g+2*S)/S-2*B)/((B-FLOOR)*(g+S)),
           extra_constant_injection_each_A=FLOOR/decay.final(g+S,S,1/b,(1.,1.))[1]-J,
           return_upper_ohm=1/g)
    scenarios={'normal':load(0,None,1.05),'no_preload':g,'only_preload':1/(96900*1.05),
        'only_reference_pair':(1/1186200+1/1186100)/1.05,'only_one_reference':1/(1186200*1.05),
        'ground_path_lost':0.}
    result['arms']={name:decay.enclosure(value,b,S,B,FLOOR) for name,value in scenarios.items()}
    result['common_link_loss']=decay.enclosure(g,None,S,B,FLOOR)
    result['isolated_zero_pickups_V']=300.
    result['isolated_full_pickups_V']=B
    result['isolated_full_pickups_after_4s_V']=credited(g,None)['at_4s_V'][1]
    return result


def heat():
    results={}
    for label,r in [('main',1e4),('R17_open',3e6),('quartet_one_open',2e4),
                    ('quartet_one_short',2e4/3)]:
        results[label]=[decay.passive_heat(C,v,load(0,None,1.05),r)for v in STARTS]
    results['short']=[decay.short(C,v) for v in STARTS]
    # CB-348 rail polarities only. Omit the regulator, pickups, startup and rectifier.
    results['reverse_550']={name:decay.passive_heat((45e-6,55e-6),(0.,550.),load(0,None,1.05),r)
                       for name,r in [('graded',1e4),('R17_open',3e6),('R17_open_one_short',2e6)]}
    return results


def sample():
    # Independent corner samples check the bound. The analytic comparison covers the intervals.
    n=0
    mx=0.
    max4=0.
    for p,e,a,kg,si,sj,v in product((40e-6,80e-6,C[0]),(40e-6,C[1]),(.95,1.05),
                            (.95,1.05),(0,1,2),(0,1,2),STARTS):
        m=decay.solve((p,e),v,load(0,0,kg),3e6*a,(S*si/2,S*sj/2),B)
        mx=max(mx,max(m.end))
        max4=max(max4,m.state(4)[1])
        n+=1
    assert n==864
    return dict(rows=n,max_floor_V=mx,max_early_at_4s_V=max4)


def derive():
    prior,old=src.linked()
    warm=src.thermal()
    design=compare(warm['reference_V'])
    return dict(release=False,hardware_verified=False,service_wait=False,operation_authorized=False,
      native_edits=False,source_sha256=src.inputs(),inputs=dict(arms_ohm=ARMS,pickup_open_V=B,
        pair_siemens=S,max_pair_A=B*S,floor_V=FLOOR,program_ohm=prior['credit_ohm'],CB348=old),
      replay=replay(prior),warm=warm,design=design,tails=tables(design,prior['credit_ohm']),
      limits=adverse(),passive=heat(),pickup_samples=sample())


if __name__=='__main__':
    report=derive()
    path=D/'results.json'
    if sys.argv[1:]==['--write']:
        path.write_text(json.dumps(report,ensure_ascii=False,allow_nan=False,indent=1)+'\n')
    elif sys.argv[1:]:
        raise SystemExit('Use --write to replace the local result. No argument checks it.')
    assert json.loads(path.read_bytes())==json.loads(json.dumps(report,allow_nan=False))
    print('record.py',report['replay'],report['pickup_samples'])
