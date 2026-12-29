"""Route the capacitor heat once between the board and the case. Keep each unknown visible."""
from itertools import product
from pathlib import Path
import json
import sys
import numpy as np
import reservoir as model
import plug_review as design
from plug_review import read,sha,L,E

RLEAD=(5.,30.,120.)
AIR=(.25,.5,1.)
SPLIT=(.4,.5,.6)
REF=105.
DEST=E/'plug-cans.json'


def analyze(case,path):
    m=case['result']
    matrix=np.array(m['land_matrix_K_W'])
    start=np.array(m['initial_mean_K'])
    power=np.array(m['base_W'])
    share=m['case_share']
    leakage=np.array(m['leakage_W'])
    current=np.array(m['mapped_A'])
    air=m['air_C']
    assert m['max_imbalance_W']<1.e-6 and m['reciprocity_error_K_W']<1.e-5
    assert np.max(abs(power-leakage-.5*current**2))<1.e-10
    assert np.max(abs(current-current[0]))<1.e-8 and air==70.
    base=share*power
    assert min(start-matrix@base)>0
    # Compare in a separate four-node solve inside model.solve. The air path
    # replaces the earlier fractional split of total capacitor losses.
    nodes={k:tuple(np.array(r[q]) for q in ('rise_K','coefficient_K_W','weights'))for k,r in m['pads'].items()}
    worst=0.
    def estimate(resistance,portion,lead,factor):
        nonlocal worst
        amps=current.sum()*np.array([portion,1.-portion])
        ripple=amps**2*resistance
        electrical=ripple+leakage
        pad,can,to_pad=model.solve(start,base,matrix,electrical,lead,model.G*factor)
        to_air=can*model.G*factor
        delta=to_pad-base
        # Ground, diode and contact heating retain the electrical currents from the parent.
        def local(k):
            x,b,w=nodes[k]
            y=x+b@delta
            if k in model.CANS:assert abs(float(w@y)-pad[model.CANS.index(k)])<1.e-7
            return float(np.max(y)+air)
        actual={k:local(k)for k in (*model.CANS,*design.DICE,'J1109')}
        worst=max(worst,float(max(abs(electrical-to_pad-to_air))))
        # At rated free-air conductance only, the maker's ripple factor implies
        # an equivalent internal increment. Hold this resistance for sensitivity.
        rint=(model.ALPHA-1.)/model.G
        return dict(esr_ohm=resistance,share_C29=portion,lead_K_W=lead,surface_fraction=factor,
          heat_W=electrical.tolist(),ripple_W=ripple.tolist(),to_air_W=to_air.tolist(),
          to_pads_W=to_pad.tolist(),mean_pad_C=(pad+air).tolist(),peak_pad_C=actual,
          case_C=(can+air).tolist(),core_ripple_C=(can+air+rint*ripple).tolist(),
          core_all_C=(can+air+rint*electrical).tolist())
    trials=[estimate(r,i,lead,factor)for r,i,lead,factor in product(model.ESR.values(),SPLIT,RLEAD,AIR)]
    assert len(trials)==81 and worst<1.e-10
    def hottest(fraction):
        # At the same air temperature, solve for the most demanding of the tested corners.
        return max(max(estimate(r,i,lead,fraction)['case_C'])for r,i,lead in product(
                  [max(model.ESR.values())],[.4,.6],RLEAD))
    cold,hot=hottest(1.),hottest(.25)
    assert hot>=cold
    for scale in AIR:
        x=max(max(q['case_C'])for q in trials if q['surface_fraction']==scale)
        assert abs(x-hottest(scale))<1.e-7
    corner=None
    if cold<REF<=hot:
        a,b=.25,1.
        for _ in range(22):
            c=.5*(a+b)
            if hottest(c)<REF:b=c
            else:a=c
        assert hottest(a)>=REF>hottest(b)
        corner=[a,b]
    # Check monotonicity over the 27 different loss and lead combinations.
    for k in range(0,len(trials),3):
        x,y,z=(np.array(t['case_C'])for t in trials[k:k+3])
        assert min(x-y)>0 and min(y-z)>0
    return dict(file=path.name,sha256=sha(path),layout=case['layout'],mode=case['condition'],
       signal=case['signal'],pitch_mm=case['h'],equilibrium_error_W=worst,
       case_at_full_C=cold,case_at_quarter_C=hot,crossing_fraction=corner,trials=trials)


def files():
    for name,mode,signal in product(design.FOLDERS,design.MODES,design.SIGNALS):
        yield E/f'cans-{name}-{mode}-1-{signal}.json'
    for mode in design.MODES:
        yield E/f'cans-spread-{mode}-0.5-453-drive-64.json'


def run(partial=False):
    expected=read(design.DEST)
    report=[]
    for path in files():
        if partial and not path.exists():continue
        q=read(path)
        assert not q['hardware_verified'] and not q['release']
        assert q['pcb']==expected['layouts'][q['layout']]
        for k,v in q['inputs'].items():assert sha(L.parent/k)==v,k
        data=analyze(q,path)
        if q['signal']=='453-drive-64':
            print('can_load.py',q['layout'],q['condition'],q['h'],data['case_at_full_C'],data['case_at_quarter_C'],
                    data['crossing_fraction'],flush=True)
        report.append(data)
    if partial:return
    assert len(report)==20
    dependencies=[Path(__file__),Path(model.__file__),Path(design.__file__),design.DEST]
    result=dict(inputs={p.name:sha(p)for p in dependencies},case_reference_C=REF,
         area_cm2=model.S,G_W_K=model.G,internal_trial_K_W=(model.ALPHA-1.)/model.G,candidate=model.PART,
         models=report,order=list(model.CANS),trial_count=sum(len(r['trials'])for r in report),
         method='Treat the pad response as linear for fixed current. Solve two cases and their pads together. Change current split only for capacitor heating. Full, half and quarter surface conductances are trials. Core increments are separate sensitivities. Ignore cooling changes on external components. No life prediction, measured impedance or release.',
         release=False,hardware_verified=False)
    if '--check'in sys.argv:assert read(DEST)==result
    else:DEST.write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':run('--partial'in sys.argv)
