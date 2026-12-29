"""Change only one fault stimulus at a time. Preserve the 10 ohm trial as a comparison."""
from pathlib import Path
import json
import sys
from itertools import product
import drive_survey as s


def edge(folder):
    trials=list(s.survey())
    seed=s.f.base(folder)
    source=json.loads((s.f.OUT/'drive-faults.json').read_text())
    rows=[]
    for case in (438,340,210,308,372):
        current=trials[case]
        assert not current.get('cold',False) and current.get('new',True) and current['fault'] in ('C8a','C8b')
        for rise,short in product((1.e-8,1.e-7,1.e-6,1.e-5,1.e-4),(10.,.1,.001)):
            cfg=dict(current,rise=rise,short=short,step=1.e-5,end=.13)
            # Check both the first capacitive spike and the delayed response of the remaining stages.
            try:
                q=s.simulate(seed,**cfg)
                ref=source['rows'][case]
                assert q['fault']==ref['fault'] and list(q['knobs'])==ref['knobs']
                row=dict(case=case,test=q,config=cfg)
                print(case,rise,short,q['peak_V'],q['grid_peak_V'],flush=True)
            except RuntimeError as err:
                row=dict(case=case,config=cfg,failed=str(err)[-160:])
                print('unresolved',case,rise,short,flush=True)
            rows.append(row)
    good=[q for q in rows if 'test' in q]
    assert good
    selected=[]
    for key in ('peak_V','grid_peak_V'):
        k=max(good,key=lambda q:q['test'][key])
        c=dict(k['config'],step=1.e-6)
        y=s.simulate(seed,**c)
        selected.append(dict(field=key,case=k['case'],config=c,refined=y,delta=abs(k['test'][key]-y[key])))
    out=dict(hardware_verified=False,method='Conductance ramp from a warm operating point. Sweep five rise times and three final resistances on five representative cases. Include both midpoint legs. Check the selected voltage and grid peaks at one tenth the step. A positive grid result outside the fitted tube model cannot rate a tube, switch or control.',checks=selected,rows=rows,complete=len(good)==len(rows))
    (s.f.OUT/'drive-edge.json').write_text(json.dumps(out,allow_nan=False)+'\n')
    print('converged',len(good),len(rows),flush=True)


if __name__=='__main__':edge(Path(sys.argv[1]))
