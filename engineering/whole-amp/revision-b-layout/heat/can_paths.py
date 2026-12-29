"""Resolve the C29 and C30 temperature responses on each Power trial. Leave the load fixed."""
import gc
from pathlib import Path
import sys
from unittest.mock import patch
import numpy as np
import plug_heat as base
import spread_stack as wide
import reservoir as cans
import coupled
from plug_heat import stack,E,sha,read,dump,hashes,inputs,bridge,DESIGNS

CAN=cans.CANS
REQ=(*CAN,*bridge.DICE,'J1109','R503','J1106','J1107','D7')
WATT=.25


def response(p,s,reference):
    # The copper temperature correction is linear at fixed current. Each response includes
    # all axial paths and copper feedback. Keep the changed power out of the circuit.
    d=DESIGNS['leads']
    bodies=bridge.Bodies(p,d,bridge.CASES['scaled'])
    pos=[p.ids.index(k)for k in CAN]
    indices=[p.ids.index(k)for k in REQ]
    q=p.p[pos]
    assert (q-p.deposit[pos]).nnz==0
    with patch.object(coupled,'Axial',lambda m,opt:bodies):
        before,t=coupled.solve(p,s,d)
        assert max(abs(before['land_C'][k]['peak_C']-reference['land_C'][k]['peak_C']) for k in REQ)<1.e-5
        assert max(abs(before['devices'][k]['body_C']-reference['devices'][k]['body_C']) for k in bridge.REFS)<1.e-5
        injections=[]
        errors=[abs(before['conservation_error_W'])]
        for i in range(2):
            add=q[[i]].toarray().ravel()*WATT
            assert abs(sum(add)-WATT)<1.e-11
            result,temp=coupled.solve(p,s,d,extra=add)
            errors.append(abs(result['conservation_error_W']))
            injections.append((temp-t)/WATT)
    response=np.column_stack(injections)
    mat=q@response
    residual=float(max(abs(mat-mat.T).ravel()))
    assert residual<1.e-5 and min(np.linalg.eigvalsh(mat))>0.
    assert response.min()>-1.e-4 and max(errors)<1.e-6
    land=p.p[indices]
    # Keep the exact competing pad cells in the compact result for the later sweep.
    pads={}
    for i,k in enumerate(REQ):
        kx=land.indices[land.indptr[i]:land.indptr[i+1]]
        weights=land.data[land.indptr[i]:land.indptr[i+1]]
        assert abs(sum(weights)-1)<1.e-9
        assert abs(weights@t[kx]+p.air-reference['land_C'][k]['mean_C'])<1.e-5
        pads[k]=dict(rise_K=t[kx].tolist(),coefficient_K_W=response[kx,:].tolist(),weights=weights.tolist())
    assert max(abs(q@t+p.air-[reference['land_C'][k]['mean_C']for k in CAN]))<1.e-5
    before_W=[s.lands[k]['W'] for k in CAN]
    assert all(s.lands[k]['inputs']['ohm']==.5 for k in CAN)
    return dict(land_matrix_K_W=mat.tolist(),initial_mean_K=(q@t).tolist(),case_share=p.m.options.to_board,
        air_C=p.air,base_W=before_W,mapped_A=[s.lands[k]['A']for k in CAN],
        leakage_W=[s.lands[k]['inputs']['leakage_W']for k in CAN],pads=pads,
        max_imbalance_W=max(errors),reciprocity_error_K_W=residual)


def run(folder,job):
    name,mode,h,signals=job.split(':')
    assert name in ('old','plug','spread') and float(h)in (.5,1)
    ctx=wide.circuit(folder,float(h),mode)if name=='spread'else stack.circuit(folder,float(h),mode,name=='plug')
    print('can_paths.py',job,flush=True)
    with ctx as p:
        for tag in signals.split(','):
            src=E/f'plug-{name}-{mode}-{h}-{tag}.json'
            out=E/f'cans-{name}-{mode}-{h}-{tag}.json'
            base_data=read(src)
            s,flag,files=inputs(folder,tag)
            assert flag is None and base_data['drive_hash']==base.sha_bytes(s.bridge)
            deps=[*files,src,Path(__file__),Path(bridge.__file__),Path(coupled.__file__),Path(cans.__file__)]
            stamp=hashes(deps)
            if out.is_file():
                saved=read(out)
                assert saved['inputs']==stamp and not saved['release'] and not saved['hardware_verified']
                continue
            reference,=[r for r in base_data['rows']if r['trial']=='scaled']
            data=response(p,s,reference)
            assert hashes(deps)==stamp
            dump(out,dict(inputs=stamp,layout=name,condition=mode,h=float(h),signal=tag,pcb=base_data['pcb_hash'],
                          result=data,injected_W=WATT,hardware_verified=False,release=False))
            print('can_paths.py',out.name,data['land_matrix_K_W'],data['reciprocity_error_K_W'],flush=True)


if __name__=='__main__':
    for job in sys.argv[2:]:
        run(Path(sys.argv[1]),job)
        gc.collect()
