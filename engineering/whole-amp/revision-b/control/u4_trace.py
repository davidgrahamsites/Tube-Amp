"""Check LTspice current probes at accepted steps with 64-bit uncompressed values."""
from pathlib import Path
from tempfile import TemporaryDirectory
import re
import json
import sys
import subprocess
import numpy as np
import u4_compare as replay
from regulator_bank import EXE

E=replay.limits.E
src=replay.src
hashfile=replay.limits.sha


def stamp(data):
    return src.sha256(data.encode()).hexdigest()


def binary(data):
    header,raw=data.split('Binary:\n'.encode('utf-16le'),1)
    info=header.decode('utf-16le')
    columns=re.findall(r'^\s*\d+\s+(\S+)\s+\S+\s*$',info.split('Variables:',1)[1],re.M)
    points=int(re.search(r'No. Points:\s*(\d+)',info)[1])
    assert len(raw)==len(columns)*points*8 and 'FastAccess' not in info, (info,len(raw))
    table=np.frombuffer(raw,'<f8').reshape(points,len(columns))
    assert np.isfinite(table).all()
    x={name.lower():col for name,col in zip(columns,table.T)}
    x['time']=abs(x['time'])
    assert all(np.diff(x['time'])>0) and abs(x['time'][-1]-.055)<1.e-9
    return x


def check(steps,j,limit):
    t=steps['time']
    prev,later=('sin','mid') if j==1 else ('mid','eout')
    v=steps['v('+prev+')']
    w=steps['v('+later+')']
    cmd=steps['v(cmd'+str(j)+')']
    i=steps['i(v'+str(j)+'mon)']
    want=np.clip((np.minimum(cmd,v)-w)/.1,0.,limit)
    error=i-want
    n=int(np.argmax(np.abs(error)))
    worst=dict(time_s=t[n],probe_A=i[n],computed_A=want[n],input_V=v[n],output_V=w[n],command_V=cmd[n])
    integrate=np.trapezoid if hasattr(np,'trapezoid') else np.trapz
    return dict(stage=j,peak_A=i.max(),excess_A=i.max()-limit,low_A=i.min(),maximum_error_A=abs(error[n]),
       error_above_10uA=int(np.count_nonzero(abs(error)>1.e-5)),absolute_error_uC=1.e6*integrate(abs(error),t),
       peak_W=max(i*(v-w)),total_mJ=1.e3*integrate(i*(v-w),t),worst=worst)


def run(folder,cases,how,idx):
    r=cases[idx]
    args=[r[k] for k in replay.FIELDS]
    source,_=src.make(args)
    assert stamp(source)==r['deck_sha256']
    d=source.split('.meas tran',1)[0]
    name,dt,options=how
    assert d.count('.tran 0 55m 0 3u')==1
    d=d.replace('.tran 0 55m 0 3u',f'.tran 0 55m 0 {dt}u')
    save='V(cmd1) V(cmd2) V(sin) V(mid) V(eout) V(res) I(V1mon) I(V2mon)'
    d+=f'.options numdgt=15 {options}\n.save {save}\n.end\n'
    cache=folder/('u4-rawcheck-'+stamp(d)+'.json')
    if cache.exists():
        return json.loads(cache.read_text())
    with TemporaryDirectory(prefix='lt3086-') as tmp:
        path=Path(tmp)/'steps.cir'
        path.write_text(d)
        p=subprocess.run([EXE,'-b',str(path)],capture_output=True,timeout=800)
        if p.returncode:
            raise RuntimeError(path.with_suffix('.log').read_bytes().decode('utf-16le')[-900:])
        x=binary(path.with_suffix('.raw').read_bytes())
    v=x['v(res)']
    t=x['time']
    trials=[check(x,j,r['limit']) for j in replay.live(r['shorted'])]
    result=dict(index=idx,settings=name,step_us=dt,options=options,source=stamp(source),deck=stamp(d),
        points=len(t),minimum_late_V=v[t>=.05].min(),maximum_V=v.max(),stages=trials)
    cache.write_text(json.dumps(result,allow_nan=False))
    print(idx,name,len(t),*[(q['excess_A'],q['maximum_error_A'],q['absolute_error_uC']) for q in trials],flush=True)
    return result


def main(folder,first=False):
    assert hashfile(src.MODEL)==src.MODEL_HASHES['LT3086.sub']
    cases=json.loads(replay.limits.RAMP.read_text())['rows']
    rows=[]
    for index in (50,51):
        for how in (('original',3,''),('tight',.5,'reltol=1e-5 abstol=1e-11 vntol=1e-7'),
                    ('tighter',.5,'reltol=1e-7 abstol=1e-13 vntol=1e-9')):
            rows.append(run(folder,cases,how,index))
            if first:return
    files=[Path(__file__),Path(src.__file__),Path(replay.__file__),src.MODEL,replay.limits.RAMP]
    out=dict(rows=rows,hardware_verified=False,release=False,hashes={p.name:hashfile(p) for p in files},
        scope='Recreate two startup cases with rounding removed. Recompute both series current commands from the raw sample at each accepted solver time. Absolute charge is the integral of absolute sample errors using trapezoids. No statement about between-step current or the actual switches.')
    (E/'u4-trace.json').write_text(json.dumps(out,allow_nan=False,indent=1)+'\n')


if __name__=='__main__':main(Path(sys.argv[1]),len(sys.argv)>2)
