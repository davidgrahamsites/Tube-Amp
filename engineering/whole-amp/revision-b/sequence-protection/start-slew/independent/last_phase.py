"""Check the slowest sampled phase again and observe a trip after its input has fallen."""
from watch_cases import run,cases,g,json
def tests():
    base=list(cases())
    yield 'worst_phase',dict(base[29][1],ns=25)
    yield 'release',dict(base[9][1],corner=0,od=0.,ms=5.)
    yield 'phase_late',dict(base[29][1],supervisor_us=120)
if __name__=='__main__':
    out=[]
    for tag,p in tests():
        r=run(p)
        print(tag,r['fault_to_off_us'],r['latch_end_V'],r['rail_end_V'],flush=True)
        out.append(dict(group=tag,**r))
    (g.E/'timing.json').write_text(json.dumps(out,allow_nan=False,indent=1)+'\n')
