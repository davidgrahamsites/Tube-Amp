"""Enable both current trips and exchange the failed switch."""
import sys,json
from paired import test,params,a

def jobs():
    for law in ('fet',1,3):
        for start in (0.,267.):
            for extra in [{},{'aux_weld':True},{'weld':True},{'stuck':'both'},{'fail':'A','stuck':'B'}]:
                yield 'both_veto',params(**extra,law=law,initial=start,main_oc=True,limit=2.6)
    for gd in (18,36):
        for oc in (False,True):
            for delay in (10,90):
                yield 'live',params(initial=267,gd_pF=gd,main_oc=oc,monitor=delay,event='guard',oc=oc,force=False,direct=oc)
    for extra in [dict(sensor='blind_both',stuck='both'),dict(fail='both'),dict(frozen=True),dict(weld=True)]:
        yield 'slow_interface',params(**extra,limit=2.6,prop=20,ns=25)
if __name__=='__main__':
    rows=[]
    for i,(kind,p) in enumerate(jobs()):
        d=test(p)
        rows.append(dict(index=i,group=kind,**d))
        print(i,kind,*(round(x,6) if x is not None else '-' for x in (d['main_off_us'],d['port_us'],d['gate_before_fault_V'],d['main_gate_V'],d['peak_V'],d['port_tail_A'])),flush=True)
    dest=a.E/'exercise.json'
    if sys.argv[-1]=='--save':dest.write_text(json.dumps(rows,indent=1,allow_nan=False)+'\n')
    assert __debug__ and rows==json.loads(dest.read_text())
