"""Check the final gate resistance against every previous shutdown challenge."""
from study import run,point
from replay501 import plan as earlier
import sys
def plan():
    for i,(kind,p) in enumerate(earlier()):
        # Retain all reserve current-disabled controls and the legacy pickups.
        yield kind,dict(p,gate=361.5,veto=1.06)
    for bus in [320,314,307]:
        for v in [267.,285.424]:
            for threshold in [1.,1.06]:
                yield 'no_voltage',point(v=v,delay=None,third=True,clamp=True,oc=True,bus=bus,ov=False,veto=threshold,gate=361.5)
    for v in (0.,267.,285.424):
        for settings in (dict(oc=True),dict(oc=False),dict(oc=False,lost=True),
                         dict(oc=False,bus=320),dict(oc=True,collapse=True,catch_uA=50),
                         dict(oc=True,gate=313.5,step=25),dict(oc=False,leak=100)):
            yield 'weld',point(**dict(dict(v=v,delay=60,third=True,clamp=True,veto=1.06,gate=361.5),**settings))
def lane(n):
    return (r for i,r in enumerate(plan())if i%2==n)
if __name__=='__main__':
    n=int(sys.argv[1])
    run(lambda:lane(n),f'final-{n}')
