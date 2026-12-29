"""Bound the second peak for a changed initial detector state. Use no invented samples."""
from math import exp, sqrt, isfinite
from pathlib import Path
from itertools import product
import json
import sys
import double_review as review
from double_review import LIMIT,RATE,E,read,sha,close

WIDTH=.0005
FIRST=.4+1/RATE
LAST=.8


def threshold(start,peak,age):
    """Return bounds on the smallest shift of the initial RMS value giving any crossing."""
    assert 0<start<LIMIT and 0<peak<.45 and FIRST<=age<=LAST
    gap=LIMIT**2-peak**2
    # All readings are at or below this peak. The old peak itself supplies one witness.
    left=FIRST if gap>=0 else LAST
    def shift(t):
        return sqrt(max(0.,start**2+gap*exp(t)))-start
    lo,hi=shift(left),shift(age)
    assert -start<=lo<=hi+1.e-12
    return [lo,hi]


def envelope(start,peak,age,width):
    """For any allowed start, the old peak gives a lower bound and the earliest age an upper."""
    assert 0<=width<start
    low=(start-width)**2-start**2
    high=(start+width)**2-start**2
    a=sqrt(max(0.,peak**2+low*exp(-age)))
    b=sqrt(peak**2+high*exp(-FIRST))
    assert a<=peak<=b
    return [a,b]


def evaluate(r,mode):
    v=r[mode]['second']
    t=v['time_s']-.3-r['phase']*.5/RATE
    index=round(t*RATE)
    close(index/RATE,t,1.e-10)
    assert 12800<=index<25600
    age=(index+1)/RATE
    start=r['initial_A']
    peak=v['peak_A']
    return dict(phase=r['phase'],skew_s=r['skew_s'],half=r['half'],start_A=start,peak_A=peak,
        age_s=age,shift_A=threshold(start,peak,age),peak_interval_A=envelope(start,peak,age,WIDTH))


def compare(raw):
    branches={}
    for model in review.CORNERS:
        cases=[r for r in raw['detector'] if r['corner']==model]
        assert len(cases)==12
        pairs={}
        for mode in ('actual','copied'):
            trials=[evaluate(r,mode) for r in cases]
            chosen=max(trials,key=lambda r:r['peak_A'])
            # Apply an equal shift in A to every opening estimate when computing the
            # threshold. For the peak envelope each initial value can move independently.
            change=[min(v['shift_A'][i] for v in trials) for i in range(2)]
            interval=[max(v['peak_interval_A'][i] for v in trials) for i in range(2)]
            assert change[0]<=change[1] and interval[0]<=chosen['peak_A']<=interval[1]
            assert (chosen['peak_A']>=LIMIT)==(change[1]<=0.)
            verdict='reached' if interval[0]>=LIMIT else 'below' if interval[1]<LIMIT else 'unresolved'
            pairs[mode]=dict(largest=chosen,common_shift_A=change,peak_interval_A=interval,comparison=verdict)
        branches[model]=pairs
    return branches


def test():
    """Compare against direct sample recurrence on unequal blocks with early and late peaks."""
    import numpy as np
    dt=np.arange(1,25601)/RATE
    tests=0
    for begin,top,initial in product((0,.391,.701),(.18,.31,.51),(.195,.259)):
        x=.21+(top-.21)*((dt>begin)&(dt<=begin+.093))
        nominal=review.monitor.state(x*x,RATE,initial**2)
        k=12800+int(np.argmax(nominal[12800:]))
        peak=sqrt(float(nominal[k]))
        age=dt[k]
        a,b=threshold(initial,peak,age)
        # At each actual sample, solve for the opening state that places it on the threshold.
        exact=sqrt(max(0.,initial**2+float(min((LIMIT**2-nominal[12800:])*np.exp(dt[12800:])))))-initial
        assert a-1.e-10<=exact<=b+1.e-10,(a,b,exact)
        low,high=envelope(initial,peak,age,WIDTH)
        for delta in (-WIDTH,0.,WIDTH,exact):
            changed=review.monitor.state(x*x,RATE,(initial+delta)**2)
            err=changed-nominal-((initial+delta)**2-initial**2)*np.exp(-dt)
            assert np.max(abs(err))<1.e-11
            y=sqrt(float(max(changed[12800:])))
            if abs(delta)<=WIDTH:assert low-1.e-10<=y<=high+1.e-10
            if delta==exact and exact>-initial:close(y,LIMIT,1.e-10)
            tests+=1
    assert threshold(.25,LIMIT,FIRST)==[0.,0.]
    return tests


def row(folder,line,step):
    f=review.double.output(line,step)
    raw=read(f)
    _,_,meta=review.double.case(folder,line,step)
    base,=[q for q in read(E/'pulse-limits.json')['rows'] if q['line_V']==line and q['step']==step]
    data=review.summarize(raw,meta,base)
    data.update(file=f.name,sha256=sha(f))
    if step==64:
        old,=[q for q in read(E/'pulse-double.json')['rows'] if q['line_V']==line]
        assert data==old
    cases=compare(raw)
    for tag in cases:
        for name in cases[tag]:
            close(cases[tag][name]['largest']['peak_A'],data['cases'][tag][name]['second_A'])
    return dict(line_V=line,steps=step,file=f.name,sha256=sha(f),cases=cases)


def summary(folder,step):
    assert RATE==32000 and LIMIT==.275 and step in (64,128)
    rows=[row(folder,k,step) for k in review.double.TARGETS]
    deps=[Path(__file__),Path(review.__file__),Path(review.double.__file__),
          E/'pulse-double.json',E/'pulse-limits.json']
    return dict(release=False,hardware_verified=False,steps=step,rows=rows,tests=test(),width_A=WIDTH,
        hashes={p.name:sha(p) for p in deps},scope='Keep the measured-model samples and masks fixed. Change only the one-second detector history just before 300 ms. A 0.5 mA variation is a sensitivity example. No start error is assigned to any real measurement. No actual trip or duty decision.')


if __name__=='__main__':
    assert __debug__ and sys.argv[2] in ('--write','--check')
    step=int(sys.argv[3]) if len(sys.argv)>3 else 64
    data=summary(Path(sys.argv[1]),step)
    path=E/f'pulse-history-{step}.json'
    s=json.dumps(data,allow_nan=False,indent=1)+'\n'
    if sys.argv[2]=='--write':path.write_text(s)
    assert path.read_text()==s
    print('History',step,data['tests'],len(data['rows']))
    for a in data['rows']:
        r=a['cases']['high']['actual']
        print(a['line_V'],r['comparison'],r['common_shift_A'],r['peak_interval_A'])
