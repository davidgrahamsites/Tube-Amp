"""Replay the added faults at the high RUN threshold. Deliberately disable one pickup."""
from extra import sweep
from testfeed import original,trials

def limit_plan():
    for idx,kind,p in sweep():
        yield idx,kind,dict(p,edge=.18,absolute=.66)
    for idx,kind,p in trials():
        if kind in ('below','device'):
            yield idx,kind,dict(p,edge=.18,tau=17,absolute=.66)
    for bus in (294,292,290,288):
        yield bus,'floor',dict(original[123][1],bus=bus,edge=.18,tau=17,absolute=.66)
    for idx in (118,122):
        for arg in [dict(rise=100),dict(prior=20)]:
            yield idx,'dc_only',dict(original[idx][1],edge=2,tau=17,absolute=.66,**arg)
    for idx,kind,p in sweep():
        yield idx,'edge_only',dict(p,edge=.18,absolute=2)
    for idx,kind,p in sweep():
        yield idx,'sensitive',dict(p,edge=.16,tau=23,absolute=.64,hot=True)
    for bus in (300,295,294,292,290,288):
        yield bus,'fine',dict(original[123][1],bus=bus,edge=.065,tau=17,absolute=.66)
