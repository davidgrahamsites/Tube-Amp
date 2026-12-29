"""Compare the changed insulation paths with the prior heat-spreading trial at fixed loads."""
from pathlib import Path
from contextlib import contextmanager
from unittest.mock import patch
import sys
import gc
import numpy as np
import plug_heat as trial
import relief_mesh as build
from plug_heat import E, read, dump, sha, sha_bytes, hashes, stack

PREVIOUS=stack.BASE/'spread/evidence'
MANIFEST='thermal-inputs.json'
RECORD=build.STORE/MANIFEST
CHOICE='scaled'
NETS={'HV_A','B_PRE','B_RAW','GND'}


def control(folder):
    stage,pcb,geo,meta=build.check(folder)
    new=read(RECORD)
    before=read(PREVIOUS/MANIFEST)
    assert new['revision']==before['revision']==meta['version']==stack.mesh.version()
    assert new['pcb_hash']==geo['pcb_hash']==sha(pcb)
    assert new['spread_source']==before['pcb_hash']==read(build.builder.CHECK)['source_hash']
    assert new['source_hash']==before['source_hash']==sha(stack.pcb('power'))
    assert not new['release'] and not new['hardware_verified']
    assert set(new['changes_since_spread'])==NETS
    assert set(new['products'])==set(before['products'])
    for loc,t in ((build.STORE,new),(PREVIOUS,before)):
        assert all(sha(loc/k)==v for k,v in t['products'].items())
    return stage,pcb,geo,meta


@contextmanager
def circuit(folder,h,mode):
    with (patch.object(stack,'verify',control),patch.object(stack,'manifest',build.manifest),
          patch.object(stack,'TRIAL',build.STORE),stack.circuit(folder,float(h),mode,True)as model):
        yield model


def source(folder,mode,h,signal):
    s,flag,src=trial.inputs(folder,signal)
    assert flag is None
    k=f'{mode}-{h}-{signal}'
    prior=E/f'plug-spread-{k}.json'
    d=read(prior)
    assert d['layout']=='spread' and d['condition']==mode and d['signal']==signal
    assert d['pcb_hash']==read(PREVIOUS/MANIFEST)['pcb_hash']
    assert d['drive_hash']==sha_bytes(s.bridge)
    r,=[r for r in d['rows']if r['trial']==CHOICE]
    deps=[prior,Path(__file__),Path(trial.__file__),*build.files(),RECORD,*trial.paths(src)]
    deps.extend(stack.BASE.parent/p for p in d['inputs'])
    deps.extend(build.STORE/p for p in read(RECORD)['products'])
    stamp=hashes(deps)
    assert all(stamp[p]==v for p,v in d['inputs'].items())
    return k,s,r,deps,stamp


def inspect(folder,mode,h,signal):
    k,s,r,paths,stamp=source(folder,mode,h,signal)
    q=read(E/f'relief-{k}.json')
    assert q['inputs']==stamp and q['drive_hash']==sha_bytes(s.bridge)
    assert q['pcb_hash']==control(folder)[-1]['stats']['pcb_hash']
    assert q['row']['branch_W']==r['branch_W']
    assert q['row']['trial']==CHOICE and not q['release'] and not q['hardware_verified']
    f=q['fields']
    assert f['hash']==sha(E/f['name'])
    with np.load(E/f['name'],allow_pickle=False)as file:
        vals=file[CHOICE]
    p=q['row']['board']['power']['peak_C']
    assert np.nanmax(vals)<=p+.001 and vals.shape[0]==2
    print('relief_heat.py',k,r['board']['power']['peak_C'],p,q['row']['land_C']['C30']['peak_C'],
          q['row']['paths']['GND']['probe_mohm'],flush=True)


def run(folder,job,check):
    mode,h,signals=job.split(':')
    meta=control(folder)[-1]
    if not check:
        with circuit(folder,h,mode)as problem:
            assert problem.t.plan['power']==.075 and len(problem.names)==430
            for signal in signals.split(','):
                k,s,r,paths,stamp=source(folder,mode,h,signal)
                row,field=trial.case(problem,s,CHOICE)
                assert row['branch_W']==r['branch_W'] and stamp==hashes(paths)
                dest=E/f'relief-{k}.json'
                path=dest.with_suffix('.npz')
                np.savez_compressed(path,**{CHOICE:field.astype(np.float32)})
                result=dict(layout='clearance',pitch_mm=float(h),condition=mode,signal=signal,row=row,inputs=stamp,
                        pcb_hash=meta['stats']['pcb_hash'],fields=dict(name=path.name,hash=sha(path)),
                        drive_hash=sha_bytes(s.bridge),stack=meta,hardware_verified=False,release=False)
                dump(dest,result)
    for signal in signals.split(','):inspect(folder,mode,h,signal)


if __name__=='__main__':
    for arg in sys.argv[2:]:
        if arg!='--check':
            run(Path(sys.argv[1]),arg,'--check'in sys.argv)
            gc.collect()
