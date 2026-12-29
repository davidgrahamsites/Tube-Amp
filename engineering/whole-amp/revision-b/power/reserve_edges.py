"""Compare the original scheduled start and a guarded reserve proof on identical decks."""
from copy import deepcopy
from pathlib import Path
from hashlib import sha256
from itertools import product
import sys
import json
import numpy as np

import reserve_samples as gate
import reserve as model
from reserve import source
sim=source.transfer
sp=sim.sp


def invalid(stream):
    findings=[]
    def check(key,change):
        a=deepcopy(stream)
        change(a)
        result=gate.evaluate(a,True)
        assert not result['valid_proof'],key
        findings.append([key,result['result']])
    for key,field,ix,value in [
            ('doubled sample','ticks',80,stream['ticks'][79]),
            ('gap','ticks',95,stream['ticks'][95]+1),
            ('invalid frame','valid',2,False),
            ('text flag','valid',26,'true'),
            ('nonfinite drop','cap_V',220,float('nan')),
            ('nonfinite shunt','shunt_V',258,float('inf')),
            ('gap in guard','grid_V',388,25.),
            ('wrong polarity','source_V',180,-36.),
            ('unready','cap_V',10,35.04),
            ('load stuck on','shunt_V',100,.093),
            ('low current','shunt_V',268,1.609),
            ('high current','shunt_V',330,4.39),
            ('no discharge','cap_V',380,stream['cap_V'][220])]:
        check(key,lambda a:a[field].__setitem__(ix,value))
    check('truncated',lambda a:a['grid_V'].pop())
    check('missing signal',lambda a:a.pop('cap_V'))
    check('wrong unit column',lambda a:a.update(volts=1))
    assert not gate.evaluate(stream,False)['valid_proof']
    findings.append(['missing recovery','recovery absent'])
    return findings


def measure(job):
    row=source.transfer_pair(job)
    times=np.asarray(sp.vector('time'))
    assert times[0]<=1.e-4 and times[-1]>=sim.END-1e-7 and np.all(np.diff(times)>0)
    ticks=np.arange(round(sim.END*gate.RATE)+1)
    grid=ticks/gate.RATE
    data=[-np.interp(grid,times,sp.vector('v('+n+')')) for n in ('pre','grid','cap','shunt','bias_out')]
    assert np.isfinite(data).all()
    start=round(sim.PROOF*gate.RATE)-200
    k=slice(start,start+gate.COUNT)
    stream=dict(ticks=ticks[k].tolist(),valid=[True]*gate.COUNT)
    stream.update({key:d[k].tolist() for key,d in zip(gate.FIELDS[1:5],data[:4])})
    pre,bus,cap,shunt,main=data
    release=row['timing_s']['release_proved']
    off=(np.abs(shunt)+gate.m.SHUNT_ERR)/(gate.m.RSH*.999)<=50e-6
    recovered=off.copy()
    for z in [pre,bus,cap]:
        recovered &= (z>=35.05)&(z<=47.95)
    recovery=sim.dwell(grid,recovered&(grid<sim.MAIN),sim.PROOF+.055)
    proof=gate.evaluate(stream,recovery is not None)
    handoff=False
    minimum=None
    if release is not None:
        j=grid>=release-.05-1.e-10
        ok=off & (pre<=29.95) & (bus-pre>=5.10)
        for v in (main,bus,cap):ok &= (v>=35.05)&(v<=47.95)
        handoff=bool(ok[j].all())
        minimum=float(min(cap[j]))
    allowed=proof['valid_proof'] and row['timing_s']['main_ready'] is not None and handoff
    result=dict(test=row,proof=proof,recovery_s=recovery,continuous_through_end=handoff,
                allowed_in_model=allowed,minimum_reserve_after_transfer_V=minimum)
    sp.cmd('remcirc')
    return result,stream


def run(folder):
    file=model.m.OUT/'reserve.json'
    originals=json.loads(file.read_text())['rows']
    assert len(originals)==96 and sim.RATE==gate.RATE
    bases={v:(folder/f'basis-{v}.cir').read_text() for v in model.m.LINES}
    rows=[]
    extra=[]
    for i,r in enumerate(originals):
        job=tuple(r[k] for k in ('mains_V','C_uF','source_end','fault','output_cap_uF'))
        trial,data=measure((bases[job[0]],*job))
        assert trial['test']['deck_sha256']==r['deck_sha256']
        assert trial['test']['play_allowed']==r['play_allowed']
        rows.append(trial)
        if not i:
            assert trial['proof']['valid_proof'],trial
            negative=invalid(data)
            print('tested sample handling',len(negative),flush=True)
        if (i+1)%12==0:print('replay',i+1,sum(z['allowed_in_model'] for z in rows),flush=True)
    for v,c,s in product((108,198,235.4,242),(8.,8.5,12.,12.5,13.),(-1,1)):
        trial,_=measure((bases[v],v,c,s,'healthy',10.))
        extra.append(trial)
    assert len(extra)==40 and not any(z['allowed_in_model'] for z in rows if z['test']['fault']!='healthy')
    output=dict(hardware_verified=False,release=False,scope='Simulated calibrated magnitudes. Same 4 kHz schedule. Check every 401-sample record, the external recovery and post-handoff data. Faults are forced even when permission is withheld. Do not drive a physical output.',
       hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),file]+[Path(x.__file__) for x in
           (gate,gate.m,model,source,sim)]},replayed=rows,extra=extra,rejections=negative)
    (model.m.OUT/'reserve-edges.json').write_text(json.dumps(output,allow_nan=False,indent=1)+'\n')
    print('extra accepted',sum(z['allowed_in_model'] for z in extra),flush=True)


if __name__=='__main__':run(Path(sys.argv[1]))
