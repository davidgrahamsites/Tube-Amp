"""Second range after the charging allowance ends. Preserve the faster original veto."""
from circuit import a,deck
from extra import ramp,sweep
from testfeed import original,cases,trials
def stage(net,limit):
    if 'Vedgeguard limit' not in net:return net
    return a.swap(net,'.end', f'Vsteady runlimit 0 {limit}\nSrun triphi tripedge front runlimit OVSW\n.end')
def fixture(p):
    return stage(ramp(p) if "prior" in p or "rise" in p else deck(p),p.get('absolute',.64))
def plan():
    for idx,kind,p in cases():yield idx,kind,dict(p,edge=.18)
    for idx,kind,p in sweep():yield idx,kind,dict(p,edge=.18)
    for idx,kind,p in trials():
        if kind in ('below','device','isolated','refine'):
            yield idx,kind,dict(p,edge=.18,tau=17)
    for bus in [294,292,290]:
        yield bus,'subfloor',dict(original[123][1],bus=bus,edge=.18,tau=17)
