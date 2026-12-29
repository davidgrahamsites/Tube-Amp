"""Compare two request lengths without treating detector interpolation as a circuit."""
from pathlib import Path
from math import log1p,expm1,sqrt
import sys
from divider import ph,FALSE,STORE,SEQUENCE,save
from train_math import o
PERIOD=400

def estimate(starts,reduced):
    low=reduced['options']['CB349']['openings_A'][0]
    high=reduced['comparison']['CB349']['old_copy_A'][0]
    fraction=reduced['circuit']['fraction']
    assert fraction==.98 and low<o.OPEN<high
    # Extend the observed 98 to 100 percent change in squared opening current
    # over an equal upward step. This is only a sizing estimate.
    change=high**2-low**2
    current=max(starts)
    assert PERIOD==400
    results=[]
    for width,drive in ((100,1.02),(20,1.02),(100,1.002)):
        share=expm1(width/1000)/expm1(PERIOD/1000)
        projection=sqrt(current**2+share*change*(drive-1)/(1-fraction))
        results.append(dict(width_ms=width,ratio=drive,fraction_remaining=share,
            projected_A=projection,margin_A=o.OPEN-projection))
    duration=1000*log1p((o.OPEN**2-current**2)*expm1(PERIOD/1000)/change)if current<o.OPEN else 0.
    return dict(baseline_options_A=starts,baseline_A=current,prior_reduced_A=low,
          prior_nominal_A=high,squared_secant_A2=change,comparisons=results,
          projected_equality_ms=duration,transient_simulated=False)

def report():
    controls=STORE/'pair.json'
    old=SEQUENCE/'evidence/reduced.json'
    pairing=ph.read(controls)
    starts=[x['opening_comparison']['CB349']['bounds']['open_A']for x in pairing['pairs']]
    files=(Path(__file__),controls,old)
    return dict(**FALSE,inputs={x.name:ph.sha(x)for x in files},**estimate(starts,ph.read(old)))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    result=report()
    save('estimate.json',result,'--check'in sys.argv)
    print(result['baseline_A'],result['comparisons'],result['projected_equality_ms'])
