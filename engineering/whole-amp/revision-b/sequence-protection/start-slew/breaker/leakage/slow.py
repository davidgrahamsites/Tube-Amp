"""A current pickup cannot distinguish all low-flow faults from normal operation."""
from study import run,point
def jobs():
    for permit in [10,60,None]:
        yield 'retained_voltage',point(v=285.424,delay=permit,third=True,clamp=True,oc=True,bus=320,
                 ms=20 if not permit else .6,step=250 if not permit else 100)
    yield 'all_blind',point(v=285.424,delay=None,third=True,clamp=True,oc=True,bus=320,ms=20,step=250,ov=False)
if __name__=='__main__':run(jobs,'slow')
