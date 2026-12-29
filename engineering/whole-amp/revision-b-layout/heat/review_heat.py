"""Solve one thermal network for both changed boards. Account for each branch exactly once."""
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
import sys
import gc
import numpy as np
import review_stack as stack
import plug_bodies as rect
import gap_model as drive
import split_load
import coupled
import flow_vectors as flow
from coupled import DESIGNS,inputs,full,hashes,sha_bytes,sources
from mesh import E,dump,read,sha,pcb

HERE=Path(__file__).resolve().parent
GROUP=('R21','R22','R145','R146')
STATES={'nominal':('leads','nominal','scaled'),'close':('leads','close','scaled'),
        'thin':('slow','close','weak'),'open':('leads','off','scaled')}
LOCATIONS={'main':('C10','R16','C14','R23','C16','R144','C141',*GROUP,'R20','J1003'),
           'power':('C29','C30','J1107','J1109','D7','D201','D202','D203','D204',*rect.REFS),
           'reverb':()}


class Sources(rect.Bodies):
    def __init__(self,p,design,rows,spacing,form):
        self.base=drive.Neighbors(p,design,rows,choice=spacing)
        self.add=rect.Extra(p,design,rect.CASES[form])
        self.ref=self.base.ref+self.add.ref
        self.index=np.r_[self.base.index,self.add.index]
        assert len(self.ref)==len(set(self.ref))==len(set(self.index))==72
        assert all(p.ids[j]==ref for j,ref in zip(self.index,self.ref,strict=True))


def dependencies(key,source):
    root=stack.LOCATIONS[key]
    return [Path(__file__),*sources(),*source,stack.STACKS[key],stack.relief.RECORD,
            root/'thermal-inputs.json',E/'power-review.json',E/f'{key if key=="wide"else "main"}-review.json',
            E/f'main-{key}-geometry.json',E/f'main-{key}-audit.json',E/'reverb-geometry.json',
            *[Path(x.__file__)for x in (stack,stack.review_ports,stack.main,stack.relief,stack.relief.build,drive,rect,
                                        split_load,coupled,stack.axial,flow)]]


def calculate(p,rows,s,state):
    kind,spacing,form=STATES[state]
    design=DESIGNS[kind]
    if state=='thin':design=replace(design,lead_diameter_factor=.50/.55)
    physical=Sources(p,design,rows,spacing,form)
    with patch.object(coupled,'Axial',lambda *args:physical):
        result,t=coupled.solve(p,s,design)
    split_load.replace_land_values(result,p,t,rows)
    assert len(result['land_C'])==432
    body=result['devices']
    for one,two in [('R21','R146'),('R22','R145')]:
        for k in [one,two]:assert abs(body[k]['power_W']-.5*s.lands[one]['W'])<1.e-11
    for k in rect.REFS:assert abs(body[k]['power_W']-s.lands[k]['W'])<1.e-11
    assert abs(result['conservation_error_W'])<1.e-6
    assert result['max_residual_W']<1.e-8
    assert abs(body['C141']['power_W'])<1.e-10
    assert abs(body['C141']['board_ports_C'][0]-result['land_C']['C141']['mean_C'])<1.e-6
    transfer=-body['C141']['to_neighbors_W']
    film=s.lands['C141']['W']
    estimate=result['land_C']['C141']['peak_C']+drive.RTH*(film+transfer)
    assert transfer>=-1.e-9
    result.update(variant=state,links=physical.base.links,
          capacitor=dict(ripple_W=film,received_W=transfer,Rth_K_W=drive.RTH,probe_C=estimate),
          heat_flow=flow.result(p,t))
    fields={}
    for tag,b in p.m.net.boards.items():
        for side,j in [('front',0),('back',-1)]:
            fields[tag+'_'+side]=(b.cells(t,j)+p.air).astype(np.float32)
        keep=[ref for which,ref in p.names if which==tag]
        if tag=='main':keep+=['R145','R146']
        hottest=sorted(keep,key=lambda ref:-result['land_C'][ref]['peak_C'])[:6]
        assert set(LOCATIONS[tag])<=set(keep)
        result['board'][tag].update(hottest=hottest)
        assert max(result['land_C'][k]['peak_C'] for k in keep)<=result['board'][tag]['peak_C']+1.e-6
    plate=result['paths']['main']['DR_P3']
    assert abs(plate['W']-s.lands['R21']['A']**2*plate['probe_mohm']/1000)<1.e-11
    result['plate_map']=plate
    result['local_W']={k:sum((a['local_W'] or 0.)for a in items.values() if 'local_W'in a)
                         for k,items in result.pop('paths').items()}
    assert abs(sum(result['local_W'].values())-result['watts']['copper_local'])<1.e-8
    del result['parts']
    return result,fields


def validate(data,h,mode,s,series,where):
    assert not data['release']and not data['hardware_verified']
    assert data['circuit']==full(s) and data['bridge_input']==sha_bytes(s.bridge)
    assert data['step_mm']==h and data['mode']==mode and data['state']==series
    assert data['boards']['power']==sha(stack.POWER) and data['boards']['reverb']==sha(pcb('reverb'))
    assert data['boards']['main']==stack.control(data['layout'])['pcb_hash']
    r=data['result']
    assert abs(r['conservation_error_W'])<1.e-6 and r['max_residual_W']<1.e-8
    assert abs(r['watts']['net_in']-r['watts']['net_out'])<1.e-6
    assert len(r['land_C'])==432 and len(r['devices'])==10
    assert len(r['heat_flow'])==3
    assert data['fields_hash']==sha(where)
    with np.load(where,allow_pickle=False)as fields:
        assert len(fields.files)==6
        for tag,q in r['heat_flow'].items():
            assert q['cell_balance_error_W']<1.e-8 and q['tile_balance_error_W']<1.e-8
            for side in ('front','back'):
                temp=fields[tag+'_'+side]
                assert np.isfinite(temp).any()and abs(float(np.nanmax(temp))-r['board'][tag][side]['peak_C'])<.0001
    print('review_heat.py',data['layout'],mode,h,data['signal'],series,
         [round(r['devices'][k]['body_C'],3)for k in GROUP],
         [round(r['board'][k]['peak_C'],3)for k in LOCATIONS],
         round(r['capacitor']['probe_C'],3),r['conservation_error_W'],flush=True)


def apply(folder,key,mode,h,signal,state,build=None):
    s,event,origin=inputs(folder,signal)
    assert event is None
    files=dependencies(key,origin)
    signature=hashes(files)
    path=E/f'review-{key}-{mode}-{h:g}-{signal}-{state}.json'
    saved=path.with_suffix('.npz')
    if build is not None:
        result,fields=calculate(*build,s,state)
        np.savez_compressed(saved,**fields)
        proof=dict(layout=key,mode=mode,step_mm=h,signal=signal,state=state,inputs=signature,
            circuit=full(s),bridge_input=sha_bytes(s.bridge),fields_hash=sha(saved),result=result,
            boards=dict(main=stack.control(key)['pcb_hash'],power=sha(stack.POWER),reverb=sha(pcb('reverb'))),
            hardware_verified=False,release=False,operation_authorized=False,
            method='One fixed electrical case. Share both original Drive losses between paired bodies. Model five separate Power lead paths. Return the copper loss at local temperature. Preserve the existing air and enclosure sensitivities. No added vent airflow.')
        assert signature==hashes(files)
        dump(path,proof)
    data=read(path)
    assert data['inputs']==signature and data['signal']==signal
    validate(data,h,mode,s,state,saved)


def run(folder,job,verify):
    key,mode,pitch,tags,trials=job.split(':')
    h=float(pitch)
    assert h in (2.,1.,.5)and mode in ('target','shielded')
    calls=[(folder,key,mode,h,tag,test)for tag in tags.split(',')for test in trials.split(',')]
    if verify:
        for q in calls:apply(*q)
    else:
        with stack.circuit(folder,h,mode,key)as build:
            for q in calls:apply(*q,build=build)
    gc.collect()


if __name__=='__main__':
    for job in sys.argv[2:]:
        if job!='--check':run(Path(sys.argv[1]),job,'--check'in sys.argv)
