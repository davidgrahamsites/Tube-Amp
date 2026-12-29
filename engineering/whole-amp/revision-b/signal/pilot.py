"""Compare the complete nonlinear bridge circuit with a measured Norton replacement."""
from pathlib import Path
import sys
import response as r
import json
import numpy as np

b=r.b
p=b.p
ac=p.ac


def bench(folder):
    # Keep these earlier test voltages independent of the actual idle point.
    fixed=dict(line_V=108,rails=dict(b_main=343,b_pre=267.11,screen_limited=336,bias_grid=-34.5))
    source,copper=p.source(folder,fixed)
    w,deck,passive=p.options(source,copper,True)[3]
    # Load the full deck first to avoid inheriting other deck options.
    cases=[(.5,'rated',100,12,None),(.5,p.loads(8)[-1],100,12,None)]
    runs=[]
    for cfg in cases:
        d=p.direct(deck,w['tap'],*cfg)
        print('full circuit',cfg,flush=True)
        result=ac.measure(d,crosscheck=True)
        runs.append(result)
        print(result['peak_dB_1k_to_100k'],flush=True)
    f,z,dc,err=b.get(folder,deck,create=True)
    rows=[]
    for cfg,test in zip(cases,runs):
        pres,load,pi,fb,snub=cfg
        j=2j*np.pi*f
        t=r.pr.components(r.pr.load_ports(z,j,8,pres,load),j,pi,fb,snub)
        q=r.metric(f,*r.pr.read(t))
        shift={param:abs(q[param]-test[src]) for param,src in [
            ('pm_deg','min_unity_angle_deg'),('gm_dB','min_gain_margin_dB'),('peak_dB','peak_dB_1k_to_100k')]}
        for i,k in enumerate(('20','82.4','1000','5000','10000','20000')):
            shift[k]=abs(q['points_dB'][i]-test['response_dB_vs_1k'][k])
        print(cfg,shift,flush=True)
        assert max(shift.values())<.02
        rows.append(dict(config=cfg,full=test,reduced=q,delta=shift))
    (p.REV/'evidence/feedback-pilot.json').write_text(json.dumps(dict(hardware_verified=False,
      method='Check the unsplit return model against the Norton equivalent at four fixed test voltages. Test input at the buffer output. Keep the real idle voltages separate. Check feedback by a second independent pair of clamped AC injections.',
      test_rails=fixed['rails'],matrix_dc=dc,tap=8,cap_pF=50,winding_error=passive,checks=rows),allow_nan=False,indent=1)+'\n')


if __name__=='__main__':bench(Path(sys.argv[1]))
