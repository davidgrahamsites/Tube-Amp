"""Test the late-time failure with unused outputs removed or stricter solver controls."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import re
import sys
import json
import current_probe as probe
from current_probe import tail,actions,ramp,scr,read,sha,E,review

METERS=('Brect','Bcontact','Bload','Bstage','Bguard')
REVISIONS=('isolate','tight','charge','trapezoid')


def modify(net,case):
    assert case in REVISIONS
    revised=net
    removed=[]
    if case=='isolate':
        for key in METERS:
            row,=[v for v in net.splitlines() if v.startswith(key+' ')]
            target=row.split()[1]
            assert len(re.findall(r'(?i)\b'+target+r'\b',net))==1
            removed.append(row)
            revised=revised.replace(row+'\n','')
        assert revised.splitlines()==[r for r in net.splitlines() if r not in removed]
    else:
        if case=='tight':
            pairs=(('reltol=0.001','reltol=.0001'),('reltol=.0005','reltol=.0001'),
                ('abstol=1n','abstol=100p'),('vntol=10u','vntol=1u'))
        elif case=='charge':pairs=(('cshunt=1e-14','cshunt=1e-14 chgtol=1e-15'),)
        else:pairs=(('method=gear maxord=2','method=trap maxord=2'),)
        for a,b in pairs:
            assert a in revised,a
            revised=revised.replace(a,b)
        assert [r for r in net.splitlines() if not r.startswith('.options')]==[r for r in revised.splitlines() if not r.startswith('.options')]
    assert revised!=net
    return revised


def path(idx,case,us):
    return E/f'pin-solver-{idx}-{case}-{us:g}.json'


def run(folder,idx,case,us,preview=False):
    source=E/review.name('ramp',idx,34,'fast',us)
    old=read(source)
    f=path(idx,case,us)
    base=old['attempts'][0]
    files=[source,Path(__file__),Path(probe.__file__),Path(actions.__file__),Path(tail.__file__),
           Path(ramp.__file__),Path(scr.__file__),Path(review.__file__)]
    meta=dict(idx=idx,step_us=us,case=case,release=False,hardware_verified=False,
        hashes={x.name:sha(x) for x in files},reference=base['fixture'],fault=old['fault'],
        scope='Numerical diagnosis of the fixed 34 V command with 20 uA at V5. No hardware, gate, timing or release decision.')
    if not preview and f.exists():
        q=read(f)
        assert all(q[k]==v for k,v in meta.items())
        return q
    rows=[]
    def circuit(*args):
        net=tail.CIRCUIT(*args)
        assert actions.bias.fixture_hash(net)==base['fixture']
        return modify(net,case)
    def trace(d,step,nodes):
        actions.bias.hold.SP.logs.clear()
        t,w,why=tail.TRACE(d,step,tuple(dict.fromkeys(nodes+tail.EXTRA)))
        result=dict(fixture=actions.bias.fixture_hash(d),samples=len(t),stop_s=float(t[-1]),reason=why)
        rows.append(result)
        if t[-1]>=base['command_s']+.18:result['history']=tail.metrics(t,w,base['command_s'])
        return t,w,why
    with TemporaryDirectory(dir=folder) as name,patch.object(actions,'E',Path(name)), \
        patch.object(actions,'circuit',circuit),patch.object(actions,'trace',trace), \
        patch.object(scr,'build',ramp.finite),patch.object(scr,'dissipation',ramp.measure):
        digest=actions.run(folder,idx,34,'fast',us,True)
        if preview:return digest
        print('falling_solve.py',idx,case,us,digest,flush=True)
        data=None
        error=None
        try:data=actions.run(folder,idx,34,'fast',us)
        except (AssertionError,ValueError) as exc:
            import traceback
            last=traceback.extract_tb(exc.__traceback__)[-1]
            error=dict(file=Path(last.filename).name,operation=last.line,error=type(exc).__name__,detail=str(exc)[:220])
    assert len(rows)==1 and rows[0]['fixture']==digest
    z=dict(**meta,trace=rows[0],problem=error,result=data)
    if data is not None:z['metrics']=probe.assess(z,old)
    temp=f.with_suffix('.pending')
    temp.write_text(json.dumps(z,allow_nan=False,indent=1)+'\n')
    temp.replace(f)
    return z


if __name__=='__main__':
    folder=Path(sys.argv[1])
    for spec in sys.argv[2:]:
        idx,case,us=spec.rstrip('P').split(':')
        z=run(folder,int(idx),case,float(us),spec.endswith('P'))
        if isinstance(z,str):print(spec,z)
        else:print(spec,z['trace']['stop_s'],z['trace']['reason'],z['problem'],flush=True)
