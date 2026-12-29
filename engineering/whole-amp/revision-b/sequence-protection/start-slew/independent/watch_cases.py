"""Check pulse expiry, primary loss, weak reception and overvoltage with the final return trial."""
import guard_trial as g
from sense_meter import run
import json,sys

def cases():
    shared=dict(count=6,fast=True,gap=True,logic_us=8.055,extra=True)
    for e in ('boot','boot_absent','boot_block','boot_slow'):
        yield 'start',dict(shared,event=e,weak=True,oc=True,limit=2.,corner=0,od=0.,ms=.85)
    for mode in ('transient_loss','command_return','primary','logic','hot_loss'):
        yield 'interlock',dict(shared,event=mode,law=1,drive_open=mode=='primary',initial=267,bleed_open=True,ms=.9)
    for law in ('fet',1,3):
        p=dict(shared,law=law,short_ch=True,bleed_open=True)
        yield 'voltage',dict(p,corner=31)
        yield 'empty',dict(p,initial=0,oc=True,ms=.6)
        yield 'charged',dict(p,initial=285.424,oc=True,ms=.6)
        yield 'supervisor',dict(p,event='guard',initial=267,ms=.6,phase_us=.7)
    yield 'supply',dict(shared,event='boot',ms=.8,minimum=True,oc=True)
    yield 'low',dict(shared,event='rise',law=1,initial=0,oc=True,bus=320,ms=.8,bleed_open=True)
    yield 'challenge',dict(shared,law=1,event='pulse_forced',oc=True)
    yield 'challenge',dict(shared,law=1,event='rise',stuck_open=True,oc=True)
    yield 'challenge',dict(shared,law=1,event='rise',pickup_open=True,oc=True,ms=.8)
    for phase in (.1,1.2,1.8,2.4):
        yield 'phase',dict(shared,event='guard',phase_us=phase,law=1,initial=267,bleed_open=True,short_ch=True,ms=.6)
    yield 'refine',dict(shared,event='guard',phase_us=.7,law=1,initial=267,bleed_open=True,short_ch=True,ms=.6,ns=25)
    yield 'refine_old',dict(law=1,event='guard',initial=267,bleed_open=True,ms=.6,short_ch=True,phase_us=.125,logic_us=8.055,extra=True,ns=25)

if __name__=='__main__':
    lane=int(sys.argv[1])
    rows=[]
    for i,(kind,p) in enumerate(cases()):
        if i%2!=lane:continue
        r=run(p)
        print(i,kind,r['fault_to_off_us'],r['sense_to_off_us'],round(r['latch_end_V'],3),round(r['gate_end_V'],4),flush=True)
        rows.append(dict(index=i,group=kind,**r))
    (g.E/f'witness-{lane}.json').write_text(json.dumps(rows,allow_nan=False,indent=1)+'\n')
