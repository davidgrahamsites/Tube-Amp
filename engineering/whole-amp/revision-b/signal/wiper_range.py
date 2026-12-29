"""Check return trim travel over the saved gain interval. Treat all select-on-test values as trials."""
from pathlib import Path
from hashlib import sha256
import json
from math import isclose

E=Path(__file__).resolve().parents[1]/'evidence'
COLD=E/'return.json'
HOT=E/'hot-filter.json'
TOL=.0025
RF=38200.
END=110.6
MIN_POT=.894
BINS=[6040,6490,6980,7500,8060,8450,8870,9310]


def sha(p):
    return sha256(p.read_bytes()).hexdigest()


def limits(fixed,pot):
    return [fixed*(1+TOL)+END,fixed*(1-TOL)+pot*MIN_POT-END]


def ranges(bounds,fixed,track):
    lo,hi=limits(fixed,track)
    return dict(fixed=fixed,pot=track,available_ohm=[lo,hi],
                reserve_ohm=[bounds[0]-lo,hi-bounds[1]])


def investigate(x):
    assert x['fixed_ohm']==5760 and not x['hardware_verified']
    n=x['fixed_ohm']+x['nominal_trim_ohm']
    gain=1+RF/n
    s={}
    for key in ['travel','extra_5pct']:
        q,=[r for r in x[key] if r['fixed']==5760]
        a=q['ends']
        bounds=[RF*(1+TOL*sign)/(gain/r['scale']-1) for r,sign in zip(a,(-1,1),strict=True)]
        for end,y in zip(a,bounds,strict=True):assert isclose(end['required_ohm'],y,abs_tol=1.e-8)
        old=ranges(bounds,5760,5000)
        trial=ranges(bounds,7500,1000)
        for end,y in zip(a,old['reserve_ohm'],strict=True):assert isclose(end['travel_left_ohm'],y)
        assert min(old['reserve_ohm'])>0 and max(trial['reserve_ohm'])<0
        s[key]=dict(bounds_ohm=bounds,original=old,trial=trial)
    pairs=[limits(r,1000) for r in BINS]
    lo,hi=s['extra_5pct']['bounds_ohm']
    overlap=[p[1]-q[0] for p,q in zip(pairs,pairs[1:])]
    assert min(overlap)>0 and pairs[0][0]<lo<hi<pairs[-1][1]
    return dict(calibration_leg_ohm=n,nominal_gain=gain,spans=s,
        coverage=[dict(fixed_ohm=r,leg_ohm=p) for r,p in zip(BINS,pairs,strict=True)],
        consecutive_overlap_ohm=overlap,minimum_overlap_ohm=min(overlap))


def sensitivity(hot):
    # Use the 2,400-step cases. Include a separate imposed wiper error for comparison.
    out=[]
    assert hot['completed']
    for row in hot['rows']:
        q,z,b=row['request'],row['result'],row['calibration']
        if row['test']!='candidate' or q['hz']!=20000 or q['steps']!=2400:continue
        r=b['drifted_leg_ohm']
        peak=z['peak_V']
        limit=z['limits_V'][q['edge']]
        rf=b['rf_ohm']
        nominal=1+rf/r
        crossing=rf/(nominal*limit/peak-1)-r
        sign=1-2*q['edge']
        assert crossing*sign>0
        values=[dict(error_ohm=d,gain_delta_pct=100*((1+rf/(r+d))/nominal-1),
             linear_peak_V=peak*(1+rf/(r+d))/nominal) for d in (10*sign,50*sign)]
        out.append(dict(pf=q['pf'],edge=q['edge'],leg_ohm=r,trim_ohm=b['trim_ohm'],
            limit_V=limit,measured_in_model_V=peak,linear_crossing_ohm=crossing,stress=values))
    assert len(out)==6
    return out


if __name__=='__main__':
    q=investigate(json.loads(COLD.read_bytes()))
    s=sensitivity(json.loads(HOT.read_bytes()))
    out=dict(inputs={p.name:sha(p) for p in (Path(__file__),COLD,HOT)},feedback_ohm=RF,
        combined_fixed_tolerance=TOL,guaranteed_fraction=MIN_POT,reserved_at_each_end_ohm=END,
        cold=q,warm=s,release=False,hardware_verified=False,
        scope='Travel uses the prior 19 to 21 dB calibration envelope. Keep the two extra five percent endpoints separate. The warm ratios approximate changes in fundamental by changes in ideal gain. The 10 and 50 ohm offsets are imposed sensitivities and do not describe static drift or contact noise.')
    (E/'wiper-range.json').write_text(json.dumps(out,allow_nan=False,indent=1)+'\n')
    print('wiper_range.py',q['minimum_overlap_ohm'],q['spans']['travel']['trial'])
    print('approximate crossing',[(r['pf'],r['edge'],round(r['linear_crossing_ohm'],3)) for r in s])
