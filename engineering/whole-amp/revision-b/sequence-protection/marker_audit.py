"""Check marker handling on a synthetic sine. Keep every saved-file hold intact."""
from hashlib import sha256
from pathlib import Path
from fractions import Fraction
from math import ceil
import json,sys
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'repeat-check'))
import saved
from saved import guard,inhibit,events,w
import test_guard as controls
from test_guard import test_winding as signal

N,R,MIN=guard.WIDTH,w.RATE,guard.RECOVERY
assert (N,R,MIN,w.SKEW)==(3200,32000,9600,8)
assert guard.WIDTH==inhibit.MAX_WIDTH and MIN==inhibit.MIN_RECOVERY
HOLD=dict(hardware_verified=False,operation_authorized=False,release=False)

def sine(hz,period):
    # Independent synthetic meter. Three starts, 1 ms of trailing reference.
    t=np.arange(3*N+3*period+32)/R
    phase=np.sin(.13+2*np.pi*hz*t)
    peak=.40
    code=np.rint(abs(phase)*peak*.1/w.LSB).astype(np.int64)
    csv=signal.exported(code,.14*phase).encode()
    return controls.File(csv),controls.File(signal.config(hz,peak)),sha256(csv).hexdigest()

def marker_case(files,period,label,count,expect):
    csv,meta,digest=files
    b=[3*N+k*period for k in range(3)]
    info=dict(basis='Synthetic sine for '+label,events=[[a,a+count]for a in b],csv_sha256=digest)
    items=(csv,meta,controls.File(info))
    plain=inhibit.read(*items)
    read=saved.review(*items,retained=False,period_samples=period)
    valid=(count==N and period-count>=MIN)
    assert plain['latched']==(count>N or period-count<MIN)
    assert read['valid']==valid and read['hold']==(not valid)
    assert (plain['latched'],read['hold'])==expect
    for row in (plain,read):
        assert all(row[k]is False for k in HOLD)
    if valid:
        prior=saved.review(*items,retained=True,period_samples=period)
        unknown=saved.review(*items,retained=None,period_samples=period)
        assert prior['hold'] and prior['valid'] and unknown['hold']and not unknown['valid']
        assert read['existing']==plain and len(read['blocks'])==2
    return dict(label=label,period=period,width=count,recovery=period-count,
           final_recovery=period-count+32-w.SKEW,latch=plain['latched'],
           adapter_valid=read['valid'],adapter_hold=read['hold'],prior_and_unknown_checked=valid,
           reason=read.get('reason',plain.get('reasons_at_end')),csv_sha256=digest,
           marker_sha256=plain['hashes']['events_sha256'])

def rows():
    over=(True,True)
    short=(False,True)
    exact=(False,False)
    for hz,period,cases in [
        (50,25600,[('100.040 ms phase 0',3202,over),('100.040 ms phase 0.5',3201,over),
         ('99.000 ms',3168,short),('99.040 ms phase 0',3170,short),
         ('99.040 ms phase 0.5',3169,short),('100.000 ms observation',3200,exact)]),
        (60,12800,[('20.000 ms',640,short),('100.000 ms observation',3200,exact)])]:
        files=sine(hz,period)
        for label,count,wanted in cases:
            yield dict(hz=hz,**marker_case(files,period,label,count,wanted))

def elapsed():
    # Independent clock error only. The existing file requires a synchronized clock.
    span=Fraction(99040,1000000)
    upper=Fraction(N,R*span)
    cases=[]
    for ratio in [Fraction(1),Fraction(101,100)]:
        sample_count=[ceil(R*ratio*span-phase) for phase in (0,Fraction(1,2))]
        cases.append(dict(clock_ratio=float(ratio),counts=sample_count,
                 maximum_elapsed_ms=float(1000*N/(R*ratio))))
    assert cases[0]['counts']==[3170,3169] and cases[1]['counts']==[3201,3201]
    return dict(upper_ratio=float(upper),trials=cases)

def cases():
    data=[Path(__file__),*[Path(q.__file__)for q in
                    (guard,saved,inhibit,events,events.reader,w,controls,signal)]]
    assert len({p.name for p in data})==len(data)
    return dict(**HOLD,synthetic=True,source={p.name:sha256(p.read_bytes()).hexdigest()for p in data},
        cases=list(rows()),independent_clock_sensitivity=elapsed(),
        policy='Preserve real event markers. A separate observation window cannot clear a physical event hold.')

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    doc=cases()
    for row in doc['cases']:
        print('marker_audit.py',row['hz'],row['width'],row['latch'],row['adapter_hold'])
    path=HERE/'evidence'/'markers.json'
    if '--check'in sys.argv or path.exists():assert json.loads(path.read_text())==doc
    else:
        path.write_text(json.dumps(doc,ensure_ascii=False,allow_nan=False,indent=1)+'\n')
        assert json.loads(path.read_text())==doc
