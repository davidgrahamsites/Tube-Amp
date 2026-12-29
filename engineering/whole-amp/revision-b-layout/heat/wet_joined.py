"""Reconnect pulse-derived cell matrices to both amplifier ports. Preserve earlier AC results."""
from pathlib import Path
from itertools import product
import json
import sys
import numpy as np
import wet_matrix as cell
from wet_matrix import ARCHES,E,F,read,sha,host,LEVELS,tag
from wet_spectrum import FREQ

OUT=E/'wet-joined.json'


def peak(values):
    index=int(abs(values).argmax())
    return dict(absolute=float(abs(values[index])),Hz=int(FREQ[index]))


def response(h,mat,baseline,prior):
    wet,e1,g1=host.verify_join(h,mat,'tank')
    dry,e2,g2=host.verify_join(h,mat,'pedal')
    r=abs(wet/baseline[0])
    db=20*np.log10(abs(dry/baseline[1]))
    assert np.isfinite(r).all() and np.isfinite(db).all()
    anchors={row['hz']:row for row in prior['points']}
    out=dict(ratio_1k=float(r[F.K]),prior_ratio_1k=prior['wet_ratio_1k'],
       change_1k=float(r[F.K]-prior['wet_ratio_1k']),wet_peak=peak(r),
       speaker_peak_for_10mV=peak(.01*wet),dry_dB=peak(db),
       crosscheck=max(e1,e2),minimum_determinant=min(g1,g2),
       points=[dict(hz=n,ratio=float(r[n//20-1]),prior=anchors[n]['wet_ratio'],
                     dry_delta_dB=float(db[n//20-1]))for n in F.POINTS])
    return out,np.stack([wet/baseline[0],.01*wet,dry/baseline[1]])


def run(folder,verify):
    ref,groups,host_stamp=host.load(folder)
    record=read(cell.OUT)
    assert sha(cell.BINS)==record['matrix_hash']
    assert not record['release'] and not record['hardware_verified']
    assert all(host_stamp['inputs'][k]==v for k,v in record['inputs'].items() if k in host_stamp['inputs'])
    source=[Path(__file__),cell.BINS,cell.OUT,Path(cell.__file__),Path(host.__file__),host.REF]
    inputs={q.name:sha(q)for q in source}
    assert all(inputs[q.name]==record['inputs'][q.name]for q in source[3:])
    baseline=[groups['open']['stock',signal][:,F.S]for signal in ('tank','pedal')]
    assert min(abs(np.array(baseline)).ravel())>1.e-7
    cases=[]
    differences=[]
    with np.load(cell.BINS,allow_pickle=False)as arrays:
        for level,state in product(LEVELS,host.STATES):
            old,=[q for q in ref['rows']if q['target_V']==level and q['K3_shunts']==state]
            cols=[]
            for arch in ARCHES:
                m=arrays[tag(arch,level)]
                details,x=response(groups[state],m,baseline,old)
                cases.append(dict(arch=arch,command_V=level,state=state,**details))
                cols.append(x)
            diff=abs(cols[1]-cols[0])
            differences.append(dict(command_V=level,state=state,ratio=peak(diff[0]),
                         for_10mV_V=peak(diff[1]),dry_ratio=peak(diff[2])))
    assert len(cases)==56 and len(differences)==28 and len(LEVELS)==7
    test=[]
    for a in ARCHES:
        current=[r for r in cases if r['arch']==a and r['state']=='open']
        diff=np.diff([r['ratio_1k']for r in current])
        assert all(diff[:-1]<0) and all(r['wet_peak']['absolute']<1.e-6 for r in current[-2:])
        test.append(dict(arch=a,decreases_at_1k=[bool(x<0)for x in diff],last_change=float(diff[-1]),
                   all_decrease=bool((diff<0).all())))
    summary=dict(points=len(cases)*len(FREQ),max_cross_error=max(r['crosscheck']for r in cases),
       min_determinant=min(r['minimum_determinant']for r in cases),
       dry_abs_dB=max(r['dry_dB']['absolute']for r in cases),
       architecture_ratio=max(r['ratio']['absolute']for r in differences),
       architecture_V_per_10mV=max(r['for_10mV_V']['absolute']for r in differences),
       prior_max_1k=max(abs(r['change_1k'])for r in cases),
       muted_per_10mV={s:max(r['speaker_peak_for_10mV']['absolute']for r in cases if r['state']==s)
                           for s in host.STATES},
       dry_command_V_per_10mV=max(r['speaker_peak_for_10mV']['absolute']for r in cases
                                 if r['command_V']>=4.995 and r['state']=='open'))
    print('wet_joined.py',summary,test,flush=True)
    assert inputs=={q.name:sha(q)for q in source}
    out=dict(inputs=inputs,host=host_stamp,rows=cases,differences=differences,summary=summary,monotonicity=test,
       model=ref['scope'],method='Use transfer from pulse pairs in the settled cell. Keep the archived trim and amplifier. Compare independent feedback solves and the original seven frequency samples. The host remains common to the two processor comparisons. Evaluate a normalized pickup signal. No acoustic, nonlinear amplitude, switching, leakage floor, magnetic feedback or hardware result.',
       hardware_verified=False,release=False)
    if verify:assert read(OUT)==out
    else:OUT.write_text(json.dumps(out,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]),'--check'in sys.argv)
