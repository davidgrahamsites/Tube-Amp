"""Run the FB-496 empty and charged supply fixtures with independent failure paths."""
from study import run,point as original
def point(**kw):
    return original(**dict(dict(clamp=not kw.get('old',False)),**kw))
import sys
def plan():
    for tag,extra in [('before',{'old':True}),('ground',{}),('reserve',{'third':True})]:
        for delay in (10,60):
            for v in (0.,267.):
                for single in ('A','B'):
                    yield tag,point(v=v,delay=delay,open=single,**extra)
    for v in (0.,267.,285.424):
        for settings in (dict(jam=1),dict(short='A',open='',low=True),dict(leak=0),dict(rev=75,cj=80,tt=150),
                         dict(weld=False),dict(collapse=True),dict(third=True,collapse=True),
                         dict(third=True,leak=100),dict(third=True,oc=True),dict(third=True,weld=False),
                         dict(third=True,lost=True),dict(third=True,step=25),dict(step=25)):
            yield 'fault',point(v=v,**settings)
        for stress in (dict(jam=2),dict(leak=125),dict(third=True,leak=125),dict(dirt=5),dict(open='both'),dict(third=True,rev=125)):
            yield 'control',point(v=v,**stress)
    for v in (0.,267.):
        for law in ('fet',3):
            for delay in (10,60):
                yield 'other',point(v=v,law=law,delay=delay)
    for v in (0.,267.):
        for r in (110000.,180000.,330000.,470000.):
            yield 'size',point(v=v,r=r)
    for v in (0.,267.,285.424):
        yield 'kick',point(v=v,third=True,collapse=True,clamp=False,unclamped_control=True)
        yield 'catch',point(v=v,third=True,collapse=True,catch_uA=50,step=25)
        yield 'hot',point(v=v,catch_uA=50,is_n=100,step=25)
def part(idx):
    return (r for i,r in enumerate(plan())if i%2==idx)
if __name__=='__main__':
    tag=int(sys.argv[1])
    run(lambda:part(tag),f'matrix-{tag}')
