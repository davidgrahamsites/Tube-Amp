"""Compare the two filled Power boards with identical circuit inputs and heat paths."""
from pathlib import Path
from unittest.mock import patch
import sys
import gc
import numpy as np
import plug_stack as stack
import plug_bodies as bridge
import coupled
from coupled import inputs,hashes,sources,DESIGNS,sha_bytes
from mesh import E,read,dump,sha

LOCAL=('J1106','J1107','J1109','J1110','R503',*bridge.DICE,'C29','C30','D7')
NETS=('HV_A','HV_B','HV_MID_A','HV_MID_B','B_RECT','B_RAW','B_SCREEN','GND','BIAS_MIN','+5V')
HERE=Path(__file__).resolve().parent


def paths(src):
    return [*sources(),*src,*map(Path,[__file__,bridge.__file__,stack.__file__,stack.axial.__file__,coupled.__file__]),
            stack.TRIAL/'thermal-inputs.json',stack.replay.CHECK,stack.replay.PATCH,HERE/'plug_planes.py',
            E/'loss-rectifier.json']


def case(model,s,label):
    d=DESIGNS['leads']
    if label=='pads':result,t=coupled.solve(model,s,d)
    else:
        x=bridge.Bodies(model,d,bridge.CASES[label])
        with patch.object(coupled,'Axial',lambda p,opt:x):
            result,t=coupled.solve(model,s,d)
    assert abs(result['conservation_error_W'])<1.e-6
    die={k:v for k,v in result['devices'].items()if k in bridge.REFS}
    assert len(die)==(0 if label=='pads'else 5)
    out={k:result[k]for k in ('condition','mm','max_residual_W','nodes','case','iterations',
          'board','balance','conservation_error_W','watts')}
    out.update(trial=label,devices=die,land_C={k:result['land_C'][k]for k in LOCAL},
          paths={k:result['paths']['power'][k] for k in NETS},
          branch_W={k:s.lands[k]['W'] for k in LOCAL})
    board=model.m.net.boards['power']
    field=np.stack([board.cells(t,j)+model.air for j in [0,len(board.index)-1]])
    assert np.nanmax(field)<=out['board']['power']['peak_C']+1.e-8
    print('plug_heat.py',label,round(out['board']['power']['peak_C'],5),
          max((r['body_C']for k,r in die.items()if k in bridge.DICE),default=None),
          out['land_C']['J1109']['peak_C'],out['conservation_error_W'],flush=True)
    return out,field


def run(folder,job):
    name,mode,h,signals,labels=job.split(':')
    assert name in ('old','plug')
    meta=stack.verify(folder)[-1]
    pitch=float(h)
    print('plug_heat.py',job,flush=True)
    with stack.circuit(folder,pitch,mode,name=='plug')as model:
        assert model.t.plan['power']==.075 and len(model.names)==430
        for signal in signals.split(','):
            s,flag,src=inputs(folder,signal)
            assert flag is None
            dep=paths(src)
            stamp=hashes(dep)
            rows=[]
            fields={}
            for label in labels.split(','):
                q,u=case(model,s,label)
                if label=='scaled':fields[label]=u.astype(np.float32)
                rows.append(q)
            result=dict(layout=name,signal=signal,condition=mode,pitch_mm=pitch,inputs=stamp,rows=rows,
                 drive_hash=sha_bytes(s.bridge),hardware_verified=False,release=False,
                 pcb_hash=meta['stats']['pcb_hash']if name=='plug'else sha(stack.pcb('power')))
            assert hashes(dep)==stamp
            target=E/f'plug-{name}-{mode}-{h}-{signal}.json'
            if fields:
                path=target.with_suffix('.npz')
                np.savez_compressed(path,**fields)
                result['fields']=dict(name=path.name,hash=sha(path))
            if name=='plug':result['stack']=meta
            dump(target,result)


if __name__=='__main__':
    for arg in sys.argv[2:]:
        run(Path(sys.argv[1]),arg)
        gc.collect()
