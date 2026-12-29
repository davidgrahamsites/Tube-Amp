"""Challenge the local enable and the distinct primary dwell without driving any hardware."""
from dataclasses import replace
from itertools import product
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import json
import sys

import local_enable as local
from local_enable import LocalEnable,Observation
R=Path(__file__).resolve().parents[1]
E=R/'evidence'
sys.path.insert(0,str(R/'power'))
import consent
from consent import Bank,Gate,COUNT,DISCONNECTED


def ready():
    g=LocalEnable()
    for t in range(5):
        y=g.sample(Observation(t,False,False))
        assert not any((y.clear,y.clock,y.active))
    return g


def strings():
    out=[]
    for bits in product((False,True),repeat=12):
        g=LocalEnable()
        q=False
        sent=[]
        for t,b in enumerate(bits):
            result=g.sample(Observation(t,b,q))
            if result.clock:
                sent.append(t)
                q=True
            assert not result.clear
        # Independent reference. Require five consecutive released samples, then one high.
        expected=[t for t in range(5,len(bits)) if bits[t] and not any(bits[t-5:t])][:1]
        assert expected==sent
        out.append(-1 if not sent else sent[0])
    return {str(t):out.count(t) for t in sorted(set(out))}


def before():
    healthy=ready()
    start=Observation(5,True,False)
    errors=[('tick',x) for x in (-1,True,4,6,5.,None)]
    errors+=[('request',x) for x in (None,1,'yes')]
    for k,v in vars(start).items():
        if k in ('tick','request'):continue
        errors.extend((k,x) for x in (None,not v))
    for name,value in errors:
        trial=deepcopy(healthy)
        r=trial.sample(replace(start,**{name:value}))
        assert r.clear and not r.clock and not r.active
        for t in range(6,15):
            r=trial.sample(Observation(t,t==14,False))
            assert r.clear and not r.clock and not r.active
    assert healthy.sample(start).clock
    slow=deepcopy(healthy)
    assert slow.sample(Observation(6,False,False)).clear
    bad=deepcopy(healthy)
    assert bad.sample(Observation(6,False,True,contacts_open=False)).clear
    result=healthy.sample(Observation(6,True,True))
    assert result.active and not result.clock
    for t in range(7,23):
        y=healthy.sample(Observation(t,t%6==0,True))
        assert y.active and not y.clock and not y.clear
    return dict(frame_errors=len(errors),missing_response=1,uncommanded_contact=1,replayed_in_service=16)


def phase():
    # Only a complete 100 us interruption between samples can be invisible to the sampled pilot.
    # Test every whole-us phase. A retained event does not depend on polling or rail decay.
    misses=[]
    g=ready()
    assert g.sample(Observation(5,True,False)).clock
    assert g.sample(Observation(6,False,True)).active
    for start in range(250):
        x=deepcopy(g)
        seen=any(start<=t<start+100 for t in (0,250))
        if not seen:misses.append(start)
        y=x.lost()
        assert y.clear and not y.active and not y.clock
        for t in range(7,28):
            r=x.sample(Observation(t,t in (7,16,26),False))
            assert r.clear and not r.active and not r.clock
    assert len(misses)==150
    return dict(width_us=100,phases=250,misses=len(misses),first=misses[0],last=misses[-1],retained=250)


def independent():
    gate=Gate()
    localgate=ready()
    assert localgate.sample(Observation(5,True,False)).clock
    first=None
    for tick in range(DISCONNECTED+1):
        local_ok=localgate.sample(Observation(tick+6,False,True))
        assert local_ok.active and not local_ok.clock
        banks=tuple(Bank(k,tick,(0.,)*n) for k,n in zip('ABW',COUNT,strict=True))
        allowed=gate.check(tick,banks,(True,True),True)
        if allowed and first is None:first=tick
    assert first==240
    assert localgate.lost().clear
    assert gate.ready and not localgate.sample(Observation(247,True,False)).active
    return dict(first_dwell_tick=first,us_per_tick=250,elapsed_ms=first*.25,loss_blocks_despite_quiet=True)


def main():
    rows=dict(requests=strings(),faults=before(),pilot=phase(),primary=independent())
    paths=[Path(__file__),Path(local.__file__),Path(consent.__file__)]
    d=dict(release=False,hardware_verified=False,hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in paths},
        rows=rows,scope='Pure logic. Start with both contacts isolated and a valid supervised controller. A retained loss blocks this session. Assume hardware removes the drive, reports the event and observes Q independently. No real-time clock, power-on reset, button conditioner, hold circuit or actual arm circuit. A new session needs deliberate service action and a valid cold start. No signal here drives the primary.')
    (E/'local-enable.json').write_text(json.dumps(d,indent=1,allow_nan=False)+'\n')
    print(rows)


if __name__=='__main__':main()
