"""Keep startup protection. Add a run-only window for small and falling currents."""
from circuit import a
from steady import plan,fixture
from extra import sweep
from testfeed import failures,original
def protected(p):
    text=fixture(p)
    if 'Vedgeguard limit' not in text:return text
    # The low-load pickup compares the existing filtered signals, not supply voltages.
    if p.get("device") and p.get("hot") and p.get('bus',550)==550:
        # Set the same armed state as the parent fixture, including the settled shunt filters.
        text=a.swap(text,'.end',""".ic V(front)=0.036 V(lag)=0.036 V(clean)=0
.ic V(r4secondary)=1 V(r4gate3)=560.15 V(r4auxsource)=550.036
.end""")
    return a.swap(text,'.end',f"""Bsmall small 0 V=min(abs(V(delta))-{p.get('sensitive',.031)},.14-V(lag))
Ssmall triphi tripedge small 0 OVSW
Einvert fall 0 delta 0 -1
Vfalllevel fallref 0 {p.get('fall_level',.12)}
Sfall triphi tripedge fall fallref OVSW
.end""")
def jobs():
    for i,g,p in plan():
        yield i,g,dict(p,absolute=.66)
    for bus in (288,290,292,294,295,300,307,314):
        yield bus,'floor',dict(original[123][1],bus=bus,edge=.18,tau=17,absolute=.66,step=25)
        yield bus,'fall',dict(original[123][1],bus=bus,edge=.18,tau=17,absolute=.66,prior=20)
    for i,k,p in sweep():
        yield i,'sensitive',dict(p,hot=True,tau=23,edge=.16,absolute=.64,sensitive=.025,fall_level=.1)
    for i in failures:
        yield i,'active_device',dict(original[i][1],device=True,hot=True,tau=23,edge=.16,absolute=.64,sensitive=.025,fall_level=.1)
