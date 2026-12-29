"""Exercise the separate fault signal on otherwise ambiguous current transfers."""
from run_range import protected
from circuit import a
from testfeed import original
def link_cases():
    for bus in (288,290,292,294,295,300,307,314):
        for delay in (20,60):
            # Both earlier switches welded and all current and voltage pickups disabled.
            yield bus,'guard_only',dict(original[123][1],bus=bus,delay=delay,prior=20,oc=False)
    for n in (118,122):
        for rise in (50,100):
            for delay in (20,60):
                yield n,'slow_signal',dict(original[n][1],rise=rise,delay=delay,oc=False)
    for v in (0.,267.,285.424):
        # Independent signal only. The final power switch also fails short.
        yield int(v),'weld_all',dict(original[123][1],bus=550,delay=20,prior=0,oc=False,v=v,stuck_power=True)
def loss(p):
    d=protected(p)
    if p.get('stuck_power'):d=a.swap(d,'.end','R4jam upstream supply .01\n.end')
    return d
