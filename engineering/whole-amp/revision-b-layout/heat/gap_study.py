"""Compare isolated cathode and plate pair trials under the same simulated excitation."""
from pathlib import Path
from unittest.mock import patch
from dataclasses import replace
import sys
import numpy as np
import plate_stack
import gap_model
from gap_model import FILM,RTH
import split_stack,split_load,coupled
from split_load import replace_land_values
from coupled import inputs,full,hashes,sources,DESIGNS,sha_bytes
from mesh import E,read,dump,sha

HERE=Path(__file__).resolve().parent
SETUPS={'control':('leads','off'),'leads':('leads','nominal'),'tight':('leads','close'),
        'slow':('slow','close'),'long':('long','close'),'thin':('slow','close')}


def cases(p,rows,s,variant,trial,field):
    kind,space=SETUPS[trial]
    d=DESIGNS[kind]
    if trial=='thin':d=replace(d,lead_diameter_factor=.50/.55)
    q=gap_model.Neighbors(p,d,rows,choice=space)
    with patch.object(coupled,'Axial',lambda model,design:q):
        v,t=coupled.solve(p,s,d)
    replace_land_values(v,p,t,rows)
    body=v['devices']
    names=['R21','R22','R145']
    if variant in ('both','film'):names.append('R146')
    for k,extra in [('R21','R146'),('R22','R145')]:
        w=body[k]['power_W']+body.get(extra,{}).get('power_W',0)
        assert abs(w-v['parts'][k]['W'])<1.e-11
    if field is not None:
        main=p.m.net.boards['main']
        for label,k in [('front',0),('back',-1)]:
            field[trial+'_'+label]=np.round(main.cells(t,k)+p.air,4).astype(np.float32)
    local=v['land_C']
    top=sorted(local,key=lambda k:local[k]['peak_C'],reverse=True)
    film=body[FILM]
    fp=v['parts'][FILM]
    assert abs(film['board_ports_C'][0]-local[FILM]['mean_C'])<1.e-6
    assert fp['inputs']['card']=='Cdbb'
    pickup=-film['to_neighbors_W']
    assert pickup>=0
    base=max(local[FILM]['peak_C'],p.air)
    hot=base+RTH*(fp['W']+pickup)
    all_w=base+RTH*(fp['W']+v['parts']['R22']['W'])
    cap=dict(ref=FILM,pad_C=local[FILM],ripple_W=fp['W'],adjacent_W=pickup,
        probe_C=hot,all_branch_C=all_w,RTH_K_W=RTH,full_voltage_reference_C=85,
        dc_limit_at_probe_V=630*(1-.0125*max(0,hot-85)) if hot<=110 else None,
        dc_limit_at_all_V=630*(1-.0125*max(0,all_w-85)) if all_w<=110 else None)
    print('gap_study.py',variant,p.tag,p.h,trial,[round(body[name]['body_C'],2)for name in names],
          round(hot,2),round(all_w,2),flush=True)
    return dict(trial=trial,assumptions=v['lead_case'],obstruction=space,links=q.links,
       parts=body,capacitor=cap,hot_lands={n:local[n]for n in top[:10]},
       near={k:local[k]for k in names+['R20','C14',FILM,'R143','J1003']},
       boards=v['board'],losses=v['watts'],balance_W=v['conservation_error_W'],
       residual_W=v['max_residual_W'],nodes=v['nodes'],condition=v['condition'])


def run(folder,job):
    variant,mode,h,signal,sequence=job.split(':')
    api=split_stack if variant=='split' else plate_stack
    opt={} if variant=='split' else dict(variant=variant)
    path,receipt=api.verify(folder,**opt)
    s,flag,source=inputs(folder,signal)
    assert not flag
    deps=sources()+source+[HERE/(n+'.py') for n in ('gap_model','gap_study','plate_stack','split_stack',
                'split_load','axial','coupled')]
    stamp=hashes(deps)
    p,stats,rows=api.thermal(folder,float(h),mode,**opt)
    fields={}
    data=[cases(p,rows,s,variant,k,fields if k=='leads' else None)for k in sequence.split(',')]
    contours=None
    if fields:
        location=E/f'gap-{variant}-{mode}-{h}-{signal}.npz'
        np.savez_compressed(location,**fields)
        contours=dict(path=location.name,sha256=sha(location))
    baseline=None
    if variant=='split' and mode=='target' and data[0]['trial']=='control':
        baseline=E/f'split-target-{h}-{signal}.json'
        prior=read(baseline)['runs'][0]
        for ref,q in prior['body'].items():
            assert abs(q['body_C']-data[0]['parts'][ref]['body_C'])<1.e-4
    assert hashes(deps)==stamp and sha(path)==receipt['pcb']
    dump(E/f'gap-{variant}-{mode}-{h}-{signal}.json',dict(variant=variant,inputs=stamp,board=receipt,
        plates=stats,geometry=rows,contours=contours,control_sha256=sha(baseline) if baseline else None,
        tests=data,circuit=full(s),bridge=sha_bytes(s.bridge),hardware_verified=False,release=False,
        method='Keep the load point, board losses and heatsinks. Divide the original electrical power equally. Solve all axial body ports and C141 with mutual conductances. Use the film pad average for the return. Compare the hotter contact plus imported and ripple heat in a separate temperature sensitivity. Do not add that estimate to the nodal result.'))


if __name__=='__main__':
    for task in sys.argv[2:]:run(Path(sys.argv[1]),task)
