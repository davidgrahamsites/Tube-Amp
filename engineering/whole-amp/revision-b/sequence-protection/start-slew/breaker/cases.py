"""Challenge the backup disconnect while the normal path is ineffective."""
import sys,json
from measure import measure
from auxiliary import E

def jobs():
    for law in ('fet',1,3):
        for delay in (10,90,120):
            yield 'guard',dict(event='guard',monitor=delay,initial=267,oc=False,law=law)
        for state in ('pulse_forced','rise'):
            yield 'overvoltage',dict(event=state,oc=False,law=law,ms=4.0)
        for start in (0.,285.424):
            yield 'overcurrent',dict(initial=start,direct=bool(start),law=law,ov=False,sensor='blind_both')
            yield 'weld',dict(initial=start,direct=bool(start),law=law,weld=True)
        yield 'blind_primary',dict(oc=False,sensor='blind_both',law=law,ms=4.)
        yield 'both',dict(event='pulse_forced',law=law,sensor='blind_both',weld=True)
    for condition in ('normal','hot'):
        extra={} if condition=='normal' else dict(ron=12.5,vt=5.,bleed_ohm=14250,drive=9.4,sense_R=25.2)
        for single in [False,True]:
            yield 'passive',dict(extra,link='float',pull_open=single,oc=False)
            yield 'restored',dict(extra,link='float',pull_open=single,oc=False,restore=True)
        yield 'open_command',dict(extra,lost=True,oc=False)
        yield 'blocked_start',dict(extra,no_arm=True)
        yield 'mains',dict(extra,initial=0.,bus=320,ov=False,sensor='blind_both')
    for extra in [dict(weld=True,initial=0.),dict(oc=False,link='float',pull_open=True),
                  dict(oc=False,event='guard',initial=267),dict(oc=False,event='pulse_forced',ms=4)]:
        yield 'refine',dict(extra,ns=25)
    # Negative controls. A late supervisor, an unmonitored tri-state output,
    # both series devices shorted, an energized gate, and silent pickups.
    yield 'late',dict(event='guard',monitor=145,initial=267,oc=False)
    yield 'retry',dict(link='float',pull_open=True,watch=False,oc=False,restore=True)
    for defect in [dict(weld=True,aux_weld=True),dict(link='stuck'),dict(oc=False,ov=False,sensor='blind_both')]:
        yield 'defeat',dict(defect,ms=4)
    # Approximate added gate and feedthrough charge and loss of one pull-down.
    for extra in (dict(gd_pF=36),dict(cap_nF=4.),dict(stray_pF=1000),dict(prop=20),dict(limit=2.)):
        yield 'sensitivity',dict(extra,event='guard',initial=267,oc=False,pull_open=True)
    yield 'high_cap',dict(link='float',pull_open=True,oc=False,cap_nF=4,gd_pF=36)
    yield 'lost_early',dict(oc=False,link='float',pull_open=True,bleed_ohm=23100.,watch=False)
    yield 'stalled',dict(oc=False,event='guard',initial=267,frozen=True)
    yield 'slow_fill',dict(oc=False,uf=90.,ms=8)
    yield 'high_start',dict(oc=False,initial=297.4,ms=.7)
    yield 'low_slope',dict(oc=False,bus=320,initial=296,ms=5)
    yield 'gate_open',dict(oc=False,link='float',restore=True,pull_open=True,cap_nF=4,gd_pF=36)
    yield 'no_start',dict(off=True,no_arm=True,initial=0.)
    yield 'rail_only',dict(oc=False,event='guard',monitor=90,initial=267,prop=10.)
def lane(tag):
    cases=list(jobs())
    rows=[]
    for i,(kind,p) in enumerate(cases):
        if i%3!=tag:continue
        try:d=measure(p)
        except Exception as ex:
            print(i,kind,'FAILED',str(ex)[:205],flush=True)
            raise
        rows.append(dict(index=i,group=kind,**d))
        print(i,kind,*(round(x,4)if x is not None else '-' for x in (d['peak_V'],d['port_delay_us'],d['end_latch_V'],d['gate_tail_V'])),flush=True)
    path=E/f'cases-{tag}.json'
    if sys.argv[-1]=='--save':path.write_text(json.dumps(rows,indent=1,allow_nan=False)+'\n')
    assert rows==json.loads(path.read_text())
if __name__=='__main__':
    assert __debug__ and sys.argv[-1] in ('--save','--check')
    lane(int(sys.argv[1]))
