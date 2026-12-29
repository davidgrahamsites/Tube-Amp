"""Replay actual fault combinations and retain failure controls."""
import json,sys
from paired import test,params,a

def suite():
    for law in ('fet',1,3):
        for delay in (10,90):
            base=dict(event='guard',initial=267,monitor=delay,law=law,oc=False)
            for defect in [dict(stuck='both'),dict(fail='both'),dict(fail='A',stuck='B'),
                           dict(frozen=True),dict(weld=True)]:
                yield 'guard',params(**base,**defect)
            yield 'backup_short',params(**base,aux_weld=True,fail='A')
        for defect in (dict(stuck='both'),dict(fail='both'),dict(sensor='blind_both'),dict(weld=True)):
            yield 'rail',params(law=law,ms=4.,oc=False,**defect)
        for start in (0.,285.424):
            yield 'current',params(initial=start,ov=False,sensor='blind_both',law=law,fail='both')
            yield 'short',params(initial=start,weld=True,limit=2.,law=law)
    for end in (8,10):
        for pull in [False,True]:
            for r in (142.5,172):
                opt=dict(cap_nF=end,gate_ohm=r,pull_open=pull,fail='both')
                yield 'dark',params(**opt,no_arm=True,off=True,initial=0.)
                yield 'float',params(**opt,link='float',restore=True,oc=False)
                yield 'weak',params(**opt,link='float',restore=True,oc=False,vt=5.,ron=12.5,drive=9.4,bleed_ohm=7790,sense_R=25.2)
    for dx in [dict(prop=20),dict(stray_pF=1000),dict(force=True,phase=0.),dict(force=True,phase=1.2),
               dict(bleed_ohm=7790,drive=9.4,vt=5.,ron=12.5,sense_R=25.2)]:
        yield 'guard',params(event='guard',monitor=90,initial=267,oc=False,fail='both',**dx)
    for dx in [dict(stuck='both',event='guard',initial=267,oc=False,monitor=90),
               dict(fail='both',oc=False,link='float',pull_open=True,restore=True),
               dict(fail='both',oc=False,ms=4),dict(weld=True,initial=0.)]:
        yield 'fine',params(**dx,ns=25)
    yield 'retry',params(link='float',restore=True,watch=False,oc=False,fail='both')
    for dx in [dict(stuck='both',link='stuck'),dict(weld=True,aux_weld=True),
               dict(ov=False,oc=False,sensor='blind_both')]:
        yield 'defeat',params(ms=4.,**dx)
    yield 'late',params(stuck='both',event='guard',initial=267,oc=False,monitor=145)

def run(lane,save=False):
    rows=[]
    for i,(kind,p) in enumerate(suite()):
        if i%2!=lane:continue
        d=test(p)
        rows.append(dict(index=i,group=kind,**d))
        print(i,kind,*(round(x,5) if x is not None else '-' for x in (d['peak_V'],d['port_delay_us'],d['main_off_us'],d['gate_before_fault_V'],d['end_latch_V'],d['port_tail_A'])),flush=True)
    dest=a.E/f'pair-{lane}.json'
    if save:dest.write_text(json.dumps(rows,indent=1,allow_nan=False)+'\n')
    assert rows==json.loads(dest.read_text())
if __name__=='__main__':
    assert __debug__ and sys.argv[-1] in ('--save','--check')
    run(int(sys.argv[1]),sys.argv[-1]=='--save')
