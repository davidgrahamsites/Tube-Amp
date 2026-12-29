"""Retain each historical attempt ID. Recompute all original numerical settings in isolation."""
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
import sys
import json
import numpy as np
from adapter import HERE,ROWS,source,route,solve,deck,BASE

E=HERE/'evidence'
sp=solve.sp
TARGETS=(10,22,34,60,61,62)
CONTROLS=(16,28,40,42,48,46,52)

def old():
    for name in ('isolated','retry','first-order'):
        rows=json.loads((HERE.parent/'evidence'/(name+'.json')).read_text())
        for pos,r in enumerate(rows):
            if 'incomplete' not in r:continue
            i=r.get('index',pos)
            assert i in TARGETS
            p=r['case']
            assert {k:v for k,v in p.items() if k not in ('trap','be')}==ROWS[i]['case']
            yield dict(id=f'{name}-{pos}',index=i,case=p,step=r['max_step_s'])

def jobs():
    yield from old()
    for i in CONTROLS:
        for dt in (1.,.25):
            yield dict(id=f'control-{i}-{dt:g}',index=i,case=ROWS[i]['case'],step=dt*1e-6)

def transform(job):
    i,p=job['index'],job['case']
    before=BASE(p)
    law=p.get('law',3)
    choice='helper' if law!='fet' else ''
    after=route(i,choice)
    if p.get('trap'):after=after.replace('method=gear','method=trap')
    if p.get('be'):after=after.replace('maxord=2','maxord=1')
    assert after.splitlines()[1]==before.splitlines()[1]
    assert after.split('.subckt PREPASS')[1]==before.split('.subckt PREPASS')[1]
    assert before!=after
    return before,after

def digest(s):return sha256(s.encode()).hexdigest()

def observe(p,row):
    def v(n):return np.asarray(sp.vector('v('+n+')'))
    def pk(a):
        assert np.isfinite(a).all()
        return float(np.max(np.abs(a)))
    t=np.asarray(sp.vector('time'))
    row['last_s']=float(t[-1])
    if t[-1]<deck.STOP-1e-9:return
    assert np.all(np.diff(t)>0)
    row['max_dt_s']=float(max(np.diff(t)))
    row['end_pre_V']=float(v('pre')[-1])
    row['turnoff_pre_V']=float(np.interp(deck.OFF,t,v('pre')))
    row['regulator_abs_V']=float(max(abs(v('xpre.regin')-v('pre'))))
    row['port_charge_C']=float(np.trapezoid(np.asarray(sp.vector('i(vmeasure)')),t))
    if p.get('fault')=='Dshort':
        drop=v('control')-v('k1')
        rs=p.get('sink',68)
        inferred=drop/(rs+.01)
        row.update(sink_branch_A=pk(inferred),wire_drop_V=pk(.01*inferred),
                   pair_split_V=pk(drop-inferred*rs-inferred*.01))
    if p.get('law',3)!='fet':
        sense=v('sense')-v('aftercut')
        measured=v('gate_offset')
        row['offset_residual_V']=pk(measured-sense)
        vt=p.get('threshold',4)
        drive=p.get('drive',10.2)
        z=np.clip((v('control')-sense-vt)/(drive-vt),0,1)
        law=(v('screen')-v('sense'))*(1e-12+z**p.get('law',3)/p.get('on',12.5))
        row['switch_residual_A']=pk(law-np.asarray(sp.vector('i(vsw)')))

def calculate(job):
    before,d=transform(job)
    p=job['case']
    meter={}
    cmd=sp.cmd
    def tap(line):
        if line.startswith('save '):
            if p.get('law',3)!='fet':line+=' v(gate_offset)'
            if p.get('fault')=='Dshort':line+=' v(k1)'
        if line=='destroy all':observe(p,meter)
        return cmd(line)
    row=dict(job=job,before=digest(before),after=digest(d),meter=meter)
    with patch.object(deck,'build',lambda _:d),patch.object(sp,'cmd',tap):
        try: row['actual']=solve.solve(p,job['step'])
        except AssertionError as exc:
            if 'timestep too small' not in str(exc).lower():raise
            row['stop']=str(exc).split('stderr doAnalyses: TRAN: ')[-1].split("', 'stderr tran")[0].strip()
    print(job['id'],job['index'],row.get('stop',row.get('actual',{}).get('input_A')),
          meter.get('switch_residual_A'),flush=True)
    return row

if __name__=='__main__':
    lane=int(sys.argv[1])
    assert lane in (0,1)
    rows=[calculate(j) for j in list(jobs())[lane::2]]
    (E/f'lane-{lane}.json').write_text(json.dumps(rows,indent=1,allow_nan=False)+'\n')
