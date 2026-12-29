"""Check actual solver initialization for each bias fixture. This is a separate short replay."""
from pathlib import Path
from hashlib import sha256
import json
import re
import sys
import numpy as np
import opening as op
import latency
import no_reserve as nr
from opening import bias

DURATION=.00025


def source(folder,i,full,seed='nominal'):
    case=list(bias.cases())[i]
    x=bias.protected((folder/f"basis-{case['line']}.cir").read_text(),case['uF'])
    if not full:x=op.idle_only(x)
    if seed!='nominal':
        for n in (['hold_cap']+(['bias_grid'] if seed=='both' else [])):
            x,num=re.subn(r' v\('+n+r'\)=\S+',' v('+n+')=-30.0',x)
            assert num==1
    if i==13:x=x.replace('.end\n','.options reltol=0.001\n.end\n')
    return x,case


def native(x,step):
    line=next(l for l in x.splitlines() if l.startswith('.ic '))
    expected={k:float(v) for k,v in re.findall(r'v\(([^)]+)\)=([^ ]+)',line)}
    assert set(expected)>={'b_main','b_screen','b_pre','b_early','bias_out','bias_filter','href'}
    nodes=tuple(dict.fromkeys(bias.SENSE+tuple(expected)+(('tap_feed',) if 'R40 tap_feed' in x else ())))
    try:
        t,w=bias.hold.traces(x,DURATION,step,nodes)
    except bias.IncompleteTransient as exc:
        return dict(match=False,missing=str(exc).split(' s:')[0])
    finally:
        bias.hold.SP.cmd('remcirc')
    values={k:float(w[k][0]) for k in expected}
    error=max(abs(values[k]-v) for k,v in expected.items())
    return dict(first_time_s=float(t[0]),requested_V=expected,first_V=values,max_error_V=error,
                match=bool(t[0]<1e-6 and error<.01),short_stop_s=DURATION)


def replay(folder,i,full,when,seed='nominal',smooth=True):
    d,job=source(folder,i,full,seed)
    x=op.primary(d,job['fault'],when,1.,10.) if smooth else bias.fault_deck(d,job['fault'],when)
    key=dict(id=i,case=job,full=full,when=when,seed=seed,finite=smooth,deck=bias.fixture_hash(x))
    cache=folder/('warmic-'+sha256((json.dumps(key)+sha256(Path(__file__).read_bytes()).hexdigest()).encode()).hexdigest()[:16]+'.json')
    if cache.exists():
        row=json.loads(cache.read_text())
        assert row['key']==key
        return row
    print(i,full,when,seed,smooth,flush=True)
    row=dict(key=key,check=native(x,job['step']))
    if not row['check']['match']:print('REJECT',row,flush=True)
    cache.write_text(json.dumps(row,allow_nan=False))
    return row


def prior(folder,i):
    if i in (10,12):return latency.replay(folder,i,False)
    if i==13:return nr.run(folder,35e-6,1.8,.001)
    return op.analyze(folder,i,False,17.5e-6 if i==14 else 35e-6)


def study(folder):
    results=[]
    for i in range(16):
        q=prior(folder,i)
        when=max(q['trip']['commands_s'].values())
        for action in (None,when):
            row=replay(folder,i,False,action)
            if action is not None:assert q['observed']['hash']==row['key']['deck']
            results.append(row)
    for i in range(7):
        results.extend(replay(folder,i,False,None,seed) for seed in ('hold','both'))
    for i in range(14):
        for smooth in (False,True):
            results.append(replay(folder,i,True,None,smooth=smooth))
    for i in (0,1,2,3):
        results.append(replay(folder,i,True,None,'both',False))
    results.append(replay(folder,2,True,None,'hold',False))
    assert len(results)==79
    output=dict(hardware_verified=False,release=False,rows=results,
        failed=[j for j,r in enumerate(results) if not r['check']['match']],
        scope='Short initialization replay. Read every .ic value from the first solver sample. A pass here alone is insufficient. Check actual prefault operating point, solver settings and completed duration of each event.',
        sources={p.name:sha256(p.read_bytes()).hexdigest() for p in (Path(__file__),Path(op.__file__),Path(bias.__file__),Path(bias.hold.__file__))})
    (bias.m.OUT/'bias-ic.json').write_text(json.dumps(output,indent=1,allow_nan=False)+'\n')
    print('replays',len(results),'failed',output['failed'])


if __name__=='__main__':study(Path(sys.argv[1]))
