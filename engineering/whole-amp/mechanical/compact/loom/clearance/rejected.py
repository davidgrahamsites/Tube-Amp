"""Exercise the rejected AC path, a larger cable and earlier wrap schedule."""
from audit import family
from apart import analyze
from curves import contain
from bends import split
from scipy.spatial import cKDTree
import numpy as np

# Retain the earlier path before the two bend adjustments.
PREVIOUS=[
 [[178,79.65,164],[178,91.80026449627746,164],[187.84973550372254,101.65,164],[200,101.65,164]],
 [[200,101.65,164],[320.,101.65,164]],
 [[320.,101.65,164],[335.7401153701776,101.65,164],
  [348.5,92.3,151.24011537017762],[348.5,92.3,135.5]],
 [[348.5,92.3,135.5],[348.5,92.3,122],[348.5,91,104],[348.5,91,79]],
 [[348.5,91,79],[348.5,91,66.29745075389175],[348.5,101.29745075389175,56],[348.5,114,56]],
 [[348.5,114,56],[348.5,135,56],[360,143,37],[383,143,37]],
 [[383,143,37],[423,143,37]]]


def check(rows,band):
    ac=next(u for u in rows if u['key']=='AC')
    others=[r for r in rows if r['key']!='AC']
    old=PREVIOUS
    c,lo,hi=contain(np.array(split(old,.5)))
    prior=dict(ac,c=c,lo=lo,hi=hi)
    # Use endpoints to show an upper bound as well as a failed lower bound.
    # The closest observed points alone must disprove the two old fits.
    tests=[prior,dict(ac,r=ac['r']+1),ac]
    gaps=analyze(tests+others,5.5)[:3,3:]
    hits={}
    for i,r in enumerate(others):
        if gaps[0,i]>=0:continue
        top=cKDTree(c[:,0]).query(r['c'][:,0])[0].min()-ac['r']-r['r']
        assert gaps[0,i]<=top<0
        hits[r['key']]=dict(lower_mm=float(gaps[0,i]),upper_mm=float(top),after_mm=float(gaps[2,i]))
    assert set(hits)=={'feedB','auxguard'}
    protect=[i for i,r in enumerate(others) if family(r)!='line']
    old_count=int((gaps[0,protect]<5.).sum())
    wide_count=int((gaps[1,protect]<5.).sum())
    assert old_count>0 and wide_count>0 and min(gaps[2,protect])>=5.
    assert min(gaps[2])>0 and ac['r']==5.5
    scores=[v['matched']for v in band['benchmarks']]
    assert scores[1]<144 and scores[2]<144 and scores[3]==144
    return dict(old_allowance_overlap=hits,old_below_goal=old_count,
         enlarged_12_mm_below_goal=wide_count,current_below_goal=0,
         current_tested=len(protect),larger_band_shortfall=144-scores[1],
         tighter_spacing_shortfall=144-scores[2])
