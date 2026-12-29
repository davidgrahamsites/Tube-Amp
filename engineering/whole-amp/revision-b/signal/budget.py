"""Compare selected lead budgets with independent control positions, cable loads and capacitor tolerances."""
from pathlib import Path
from itertools import product
import numpy as np
import json
import sys
import wire
from wire import f

BUDGETS={
 'equal_1':[1]*8,
 'equal_2':[2]*8,
 'mixed':[1,6,1,1,2,10,10,1],
 'relaxed':[1.5,10,1.5,1.5,3,10,10,1.5],
 'equal_3':[3]*8,
}


def settings():
    for row in f.ARCHIVE['baselines']:
        yield row['config'],None
    gen=np.random.default_rng(363)
    for name in ['clean','dirty']:
        for _ in range(72):
            p={ref:float(gen.uniform(.05,1.)) for ref in sorted(f.POTS)}
            yield dict(channel=name,volume=.5,tone=.5,gain=.5),p


def run(folder):
    seed=f.base(folder)
    measured=[]
    peak={}
    profiles=list(settings())
    for idx,(cfg,p) in enumerate(profiles):
        for mode in ('normal','unity'):
            src=f.wired(seed,**cfg,individual=p,source=mode)
            ref=f.wired(seed,**cfg,individual=p,source=mode,version='native')
            before,_,orig,g=f.run(ref,steps=401)
            for film,mid in ((209,20),(231,10)):
                trial=src.replace(' 220n\n',f' {film}n\n').replace('Cgrade grade_half 0 10p',f'Cgrade grade_half 0 {mid}p')
                assert trial.count(f' {film}n\n')==2 and 'Cgrade grade_half 0' in trial
                for label,caps in BUDGETS.items():
                    wires=''.join(f.network(c,c/2,[f'RV{n}']) for n,c in enumerate(caps,1))
                    after,_,tag,t=f.run(trial+wires,steps=401)
                    assert np.array_equal(g,t)
                    diff={k:wire.compare(after[k],before[k],t) for k in ('external_send','low')}
                    a=max(abs(k['worst_dB']) for k in diff.values())
                    row=dict(position=idx,source=mode,cap_nF=film,mid_pF=mid,group=label,
                        original=orig,trial=tag,diff=diff,largest_dB=a)
                    measured.append(row)
                    if (label not in peak) or a>peak[label][0]['largest_dB']:
                        peak[label]=row,trial+wires,ref
        if idx%10==0:print('index',idx,flush=True)
    records={}
    for label,(row,src,ref) in peak.items():
        high,_,_,g=f.run(src,steps=4001)
        old,_,_,_=f.run(ref,steps=4001)
        detail={k:wire.compare(high[k],old[k],g) for k in ('external_send','low')}
        cases=[x for x in measured if x['group']==label]
        records[label]=dict(worst=row,high_resolution=detail,
              groups={k:dict(total=len(sub),passed=sum(v['largest_dB']<=1 for v in sub),highest_dB=max(x['largest_dB'] for x in sub))
                 for k,sub in (('synchronized',[z for z in cases if z['position']<36]),
                               ('independent',[z for z in cases if z['position']>=36]))})
        print(label,row['largest_dB'],records[label]['groups'],flush=True)
    assert len(measured)==3600
    (f.OUT/'panel-budget.json').write_text(json.dumps(dict(hardware_verified=False,profiles=profiles,budgets_pF=BUDGETS,summary=records,
        scope='Model limits for the 100 Hz to 20 kHz comparison. Measure lead-to-reference and pair capacitance separately. Each trial sets the pair value to half of the lead value. Include normal and 100 ohm unity pedal states. All trials compare the changed signal with the corresponding unloaded original control setting. Fixed nominal valve models and fixed rails. No wire length or spacing inferred.',
        samples=measured),allow_nan=False,separators=(',',':'))+'\n')


if __name__=='__main__':run(Path(sys.argv[1]))
