"""Check both critical responses, each lowest loop margin and opposite-polarity H controls."""
import sys
from matrix import CHOSEN,edge
import fixture as f
from fixture import h,p
_paths=sys.path[:]
try:
    sys.path.insert(0,str(f.PREV))
    from corners import admittance
finally:
    sys.path[:]=_paths


def state_of(r):
    return tuple(r[k] for k in p.key(p.STATES[0]))


def run(parts,area,lib):
    rows=[r for tag in ('low','high') for r in h.read(f.HERE/('evidence/'+tag+'.json'))['rows']]
    fine={}
    for unit in 'AB':
        i=min(range(len(rows)),key=lambda j:rows[j]['loops'][unit]['minimum_phase_deg'])
        r=rows[i]
        d=f.deck(parts,area,state_of(r),CHOSEN,r['scales'])
        fine[unit]=dict(row=i,loop=p.sweep(d,lib,unit,400),independent=admittance(d,lib,unit))
    # A 10 ns maximum step confirms both signs at each largest K peak.
    worst=[]
    for sig in ('B','bias','A'):
        for k in [0,1]:
            i=max(range(len(rows)),key=lambda j:rows[j]['steps'][sig][k]['peak_mV'])
            r=rows[i]
            d=f.deck(parts,area,state_of(r),CHOSEN,r['scales'])
            m=edge(d,lib,sig,[1,-1][k],10)
            orig=r['steps'][sig][k]
            worst.append(dict(signal=sig,row=i,step=m,peak_error_mV=m['peak_mV']-orig['peak_mV'],
                              time_change_us=m['settle_us']-orig['settle_us']))
            print(sig,k,i,m['peak_mV'],m['settle_us'],flush=True)
    # Compare like stimuli with a signed 10 mV input change in the original circuit.
    negative=[]
    for state in p.STATES:
        d=f.deck(parts,area,state,f.H)
        negative.append(dict(**p.key(state),steps={u:edge(d,lib,u,-1,40) for u in ('A','B','bias')}))
    # Sample the same load in both variants for the reader figure.
    state=p.STATES[3]
    traces={}
    for tag,values in [('H',f.H),('K',CHOSEN)]:
        d=f.deck(parts,area,state,values)
        traces[tag]={u:edge(d,lib,u,1,10,True) for u in ('B','bias')}
    files=f.source_files('matrix.py','crosscheck.py','evidence/low.json','evidence/high.json')
    source=f.PREV/'corners.py'
    files[str(source.relative_to(h.g.WHOLE))]=h.digest(source)
    return dict(files=files,fine=fine,worst=worst,H_negative=negative,trace_state=p.key(state),
                step_us=.01,traces=traces)


if __name__=='__main__':
    print('feedback-response crosscheck.py',flush=True)
    f.script(run,'crosscheck')
