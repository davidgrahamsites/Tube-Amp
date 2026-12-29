"""Check a separate RUN current threshold with every voltage cue lost."""
from study import point,run
def cases():
    for bus in [320,314,307]:
        for v in [267.,285.424]:
            for threshold in [1.0,1.06]:
                yield 'run',point(v=v,delay=None,third=True,clamp=True,oc=True,bus=bus,ov=False,veto=threshold)
    for step in [10,50,75]:
        from replay501 import partition
        yield 'refine',dict(list(partition(0))[44][1],step=step)
if __name__=='__main__':run(cases,'low')
