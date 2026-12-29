"""Run two independent lanes. Preserve timings and adverse controls."""
from readings import E,solve,json,sys

def jobs():
    for v in (0.,267.,285.424):
        for key,changes in [('through',{}),('fine',dict(ns=25)),('weak',dict(weak=True)),
             ('blind',dict(weld=False,direct=False)),('lost',dict(lost=True,pull_open=True,oc=False)),
             ('slow',dict(delay=20,stray=1000)),('reverse',dict(leak=0,return_path='short')),
             ('leaky',dict(leak=125,direct=False)),('late',dict(permit=145,oc=False)),
             ('supply',dict(oc=False,permit=60))]:
            yield key,dict(v=v,**changes)
    for name,extra in [('voltage',dict(oc=False)),('no_signal',dict(oc=False,ov=False)),
             ('three_shorts',dict(weld3=True)),('held',dict(stuck=True)),
             ('low_flow',dict(bus=320)),('separate_permit',dict(bus=320,permit=60))]:
        yield name,dict(v=285.424,ms=4.0 if name=='voltage' else (2.4 if name!='low_flow' else .6),**extra)
    for speed in (0,500):
        for weak in (False,True):
            yield 'start',dict(v=0.,boot=True,ramp=speed,weak=weak,ms=1.)
if __name__=='__main__':
    lane=int(sys.argv[1])
    results=[]
    for i,(tag,p)in enumerate(jobs()):
        if i%2!=lane:continue
        r=solve(p)
        print(i,tag,*[round(r[k],6) if r[k]is not None else None for k in ['port_us','peak_V','tail_A','latch_V','supply_end_V']],flush=True)
        results.append(dict(index=i,group=tag,**r))
        (E/f'lane-{lane}.json').write_text(json.dumps(results,indent=1,allow_nan=False)+'\n')
