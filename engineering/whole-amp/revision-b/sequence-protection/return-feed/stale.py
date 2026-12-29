"""Exercise delayed rises and restart replays across loss of J2 power."""
from exercise import frame,trace,clean,Switch,Outputs,later,replace,copy,loss
from itertools import product


def edge():
    # The completion flag is a distinct model input from the voltage window.
    # Qualify the 0.5 s interval even when the supply is already above 14.5 V.
    results=[]
    for v,duration,plateau in product((14.5,14.51,15.,15.4,15.75),
            (1200,2100,7600,15500,29600,50000,75300,99900,100000),(False,True)):
        g=Switch(1,1)
        for j in range(4):g.read(frame(j,reset=j==1,arm=j==3))
        first=gate=start=0
        for j in range(4,608):
            elapsed=(j-3)*1000
            raw=v*min(elapsed/duration,1.)
            if plateau and elapsed>=duration*.25:raw=max(14.5,raw)
            if raw>=14.5 and not first:first=elapsed
            m=frame(j,arm=True,raw=raw,va=11.,settled=elapsed>=duration)
            r=g.read(m)
            assert r.raw and not r.enable
            if r.step=='settle' and not start:start=elapsed
            if r.en5:
                gate=elapsed
                break
        assert gate-start==500000 and 0<=start-duration<1000 and start>=first>0
        results.append(dict(rail_V=v,rise_us=duration,early_plateau=plateau,
             trip_us=first,complete_us=start,gate_us=gate,prior_shortfall_us=start-first))
    assert len(results)==90
    # No completed rise. No transition after the 100 ms timeout.
    for v in (14.49,14.5,15.,15.75):
        g=Switch(1,1)
        for j in range(4):g.read(frame(j,reset=j==1,arm=j==3))
        for j in range(4,107):
            r=g.read(frame(j,raw=v,arm=True))
            assert not r.en5 and not r.enable and r.raw==(j<=103)
    return dict(rises=len(results),early=sum(x['prior_shortfall_us']>0 for x in results),
           worst_early_us=max(x['prior_shortfall_us']for x in results),
           shortest_wait_us=min(x['gate_us']-x['complete_us']for x in results),late_lockout=4),results


def reuse():
    state=clean()
    challenged=0
    for label,(control,prev) in state.items():
        bad=[later(prev,boot=n)for n in (None,False,1.,0,2,2**32)]
        bad+=[later(prev,settled=1),later(prev,raw=10**600)]
        if label!='input':bad.append(later(prev,settled=not prev.settled))
        else:bad.append(later(prev,settled=True,raw=14.499))
        for sample in bad:
            loss(copy(control),sample)
            challenged+=1
    # Replay the complete sequence within one boot, then in a later boot.
    first=list(trace())
    count=0
    for n in (1,15,2**32-2):
        g=Switch(n,n)
        for row in first:r=g.read(replace(row,boot=n))
        assert r.enable
        assert g.read(later(row,power_ok=False))==Outputs()
        for lane in (g,Switch(n+1,n+1)):
            for m in first:
                assert lane.read(replace(m,boot=n))==Outputs()
                count+=1
    invalid=0
    for a,b in ((0,0),(1,2),(None,1),(False,False),(2**32,2**32),(1.,1),(1,None)):
        g=Switch(a,b)
        for raw in first:assert g.read(raw)==Outputs()
        invalid+=1
    assert challenged==72 and count==3258
    return dict(malformed=challenged,replayed_frames=count,whole_old_sequences=6,invalid_token_pairs=invalid)
