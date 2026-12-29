"""Compare the faster passive return using the same charge model."""
import guard_trial as g
from sense_meter import run
import json
def compare():
    yield 'power_base',dict(event='boot',ms=.7,minimum=True,oc=True)
    for n in (5,6):
        base=dict(count=n,fast=True)
        for weak in (False,True):
            yield 'boot',dict(base,event='boot',ms=.7,minimum=True,weak=weak,oc=True,limit=2.)
        for phase in (.1,.7,1.2,1.8,2.4):
            yield 'guard',dict(base,law=1,phase_us=phase,event='guard',initial=267,bleed_open=True,ms=.65,
                        short_ch=True,logic_us=8.055,extra=True)
    for law in ('fet',1,3):
        base=dict(law=law,fast=True,count=6,bleed_open=True,logic_us=8.055,extra=True,short_ch=True)
        for ev in ('primary','command_return'):
            yield 'loss',dict(base,event=ev,initial=267,ms=1.,drive_open=ev=='primary')
        yield 'current',dict(base,oc=True,initial=0,ms=.7)
        yield 'voltage',dict(base,corner=31,od=.020,initial=285.424)
    yield 'refine',dict(law=1,count=6,fast=True,phase_us=.1,event='guard',initial=267,
                    bleed_open=True,ms=.65,short_ch=True,logic_us=8.055,extra=True,ns=25)
if __name__=='__main__':
    results=[]
    for i,(group,p) in enumerate(compare()):
        r=run(p)
        print(i,group,p.get('count'),r['fault_to_off_us'],r['sense_to_off_us'],r['bias_run_W'],r['gate_end_V'],flush=True)
        results.append(dict(group=group,**r))
    (g.E/'return.json').write_text(json.dumps(results,allow_nan=False,indent=1)+'\n')
