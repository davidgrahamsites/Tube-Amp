"""Apply the earlier J1109 source cases to the track-only spread trial."""
import gc
from pathlib import Path
import sys
import numpy as np
import plug_heat as trial
import spread_stack as stack
from plug_heat import E, read, dump, sha, sha_bytes, hashes


def run(folder,job):
    mode,h,signals,labels=job.split(':')
    meta=stack.verify(folder)[-1]
    print('spread_heat.py',job,flush=True)
    with stack.circuit(folder,float(h),mode)as model:
        assert model.t.plan['power']==.075 and len(model.names)==430
        for signal in signals.split(','):
            s,flag,src=trial.inputs(folder,signal)
            assert flag is None
            anchor=E/f'plug-plug-{mode}-{h}-{signal}.json'
            reference=read(anchor)
            assert reference['drive_hash']==sha_bytes(s.bridge)
            assert reference['pcb_hash']==stack.maker.BASE
            dep=[*trial.paths(src),stack.maker.BASE_OUT/'thermal-inputs.json',*stack.files(),Path(trial.__file__),Path(__file__),anchor]
            stamp=hashes(dep)
            assert all(stamp[k]==v for k,v in reference['inputs'].items())
            rows=[]
            fields={}
            for label in labels.split(','):
                control,=[q for q in reference['rows'] if q['trial']==label]
                q,u=trial.case(model,s,label)
                assert q['branch_W']==control['branch_W']
                if label=='scaled':fields[label]=u.astype(np.float32)
                rows.append(q)
            assert hashes(dep)==stamp
            target=E/f'plug-spread-{mode}-{h}-{signal}.json'
            result=dict(layout='spread',signal=signal,condition=mode,pitch_mm=float(h),inputs=stamp,rows=rows,
                        drive_hash=sha_bytes(s.bridge),hardware_verified=False,release=False,
                        pcb_hash=meta['stats']['pcb_hash'],stack=meta)
            if fields:
                path=target.with_suffix('.npz')
                np.savez_compressed(path,**fields)
                result['fields']=dict(name=path.name,hash=sha(path))
            dump(target,result)


if __name__=='__main__':
    for job in sys.argv[2:]:
        run(Path(sys.argv[1]),job)
        gc.collect()
