"""Record extra socket measurements without changing the guarded burst circuit."""
import json
import sys
from pathlib import Path
import guard_burst as burst
import socket_meter as meter
import repeat_sensor as train
from speaker_cases import choose
from rating_windows import sha,read,E


def measure(folder,line,steps):
    deck,nodes,spec=burst.setup(folder,line,steps)
    original=E/f'guard-burst-{line}-{steps}.json'
    target=E/f'socket-burst-{line}-{steps}.json'
    paths=[Path(__file__),Path(train.__file__),Path(meter.__file__),meter.LIMITS,Path(burst.__file__)]
    if target.exists() and original.exists():
        old=read(target)
        if old['hashes']=={p.name:sha(p) for p in paths+[original]} and old['fixture']==spec['fixture']:
            return
    if original.exists():
        saved=read(original)
        assert all(saved[k]==v for k,v in spec.items())
    print('socket_burst.py',line,steps,'same fixture',spec['fixture'],flush=True)
    t,w=burst.p.rated.run_transient(deck,nodes,.7,steps,.7)
    row=dict(spec)
    burst.analyze(t,w,deck,row)
    data=meter.observe(t,w)
    for leg,d in data.items():
        for k,name in [(2,'before'),(3,'clipped'),(4,'immediate'),(6,'late')]:
            assert abs(d['blocks'][k]['sense_average_A']-row['electrodes'][name][leg]['sense_A'])<1.e-10
    if original.exists():
        # Keep the first receipt. Require identical values from the repeated circuit.
        assert saved==json.loads(json.dumps(row)),original.name
    else:
        original.write_text(json.dumps(row,allow_nan=False,indent=1)+'\n')
    repeated=train.replay(t,w,row)
    report=dict(repeated=repeated,hardware_verified=False,release=False,line_V=line,steps=steps,fixture=spec['fixture'],
        inputs_A=[0.,.125],samples=len(t),outputs=data,
        thresholds_A=meter.trial()[:2],hashes={p.name:sha(p) for p in paths+[original]},
        scope='Postprocess the unfiltered shunt currents. Each input sees an ideal nonloading RC observer. Report samples and within-step upper comparisons. The actual shunt, filter loading and propagation require separate verification.')
    target.write_text(json.dumps(report,allow_nan=False,indent=1)+'\n')
    print(line,steps,max(q['upper_125mA_initial_A'] for side in data.values() for q in side['RC']),flush=True)


if __name__=='__main__':
    meter.self_test()
    train.self_test()
    for count in sys.argv[3:]:measure(Path(sys.argv[1]),choose(sys.argv[2]),int(count))
