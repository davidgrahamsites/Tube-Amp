"""Measure H under both stimuli and cross-check the earlier table with the pin-7 meter."""
import fixture as f
from fixture import p,h


def run(parts,area,lib):
    rows=[]
    saved=h.read(f.PREV/'evidence/nominal.json')
    for state in p.STATES:
        d=f.deck(parts,area,state,f.H)
        old={r['unit']:r for r in saved['rows'] if all(r[k]==v for k,v in p.key(state).items())}
        step={i:f.pulse(d,lib,i) for i in ('A','B','bias')}
        for k in 'AB':
            assert abs(step[k]['peak_mV']-old[k]['step']['peak_mV'])<.005
        rows.append(dict(**p.key(state),steps=step))
        print(state,step['B']['peak_mV'],step['bias']['peak_mV'],step['bias']['pin7_max_uA'],flush=True)
    return dict(files=f.source_files('baseline.py'),rows=rows,max_step_ns=40,revision='T05-H')


if __name__=='__main__':
    print('feedback-response baseline.py',flush=True)
    f.script(run,'baseline')
