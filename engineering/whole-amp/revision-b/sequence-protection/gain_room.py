"""Recover opening gain equalities from stored squared detector responses."""
from itertools import combinations
from pathlib import Path
from math import exp,sqrt
from hashlib import sha256
import json,sys

HERE=Path(__file__).resolve().parent
FILE=HERE/'evidence'/'gain-room.json'
HOLD=dict(release=False,operation_authorized=False,hardware_verified=False)
OPEN=.264
START=.0005
LABELS=('CB349','RESI_trim','RESI_raw','RESI_solder')
TESTS={'control':('evidence/control.json',.8),'limited':('evidence/limited.json',.8),
       'reduced':('evidence/reduced.json',.4),'width':('evidence/width.json',.8),
       'synchronous':('evidence/synchronous.json',.8),
       'short':('program/evidence/train-short.json',.4),'full':('feed/evidence/full.json',.4)}

def read(path):
    return json.loads(path.read_text())

def digest(path):
    return sha256(path.read_bytes()).hexdigest()

def interp(x,y,active):
    a,b,c=sorted(active,key=lambda i:x[i])
    d1=(y[b]-y[a])/(x[b]-x[a])
    d2=((y[c]-y[b])/(x[c]-x[b])-d1)/(x[c]-x[a])
    # q(g) = sum(w*((1+g)|V|/R + delta)^2), w >= 0.
    # Reconstruct the seed window before its independent opening allowance.
    assert d2>0 and d1-d2*(.20+x[a]+x[b])>0
    return lambda g:y[a]+(g-x[a])*(d1+(g-x[b])*d2)

def trace(gains,rows,memory):
    start=[(q['openings_A'][0]-START)**2 for q in rows]
    fields=[start,*zip(*(q['forcing_A2']for q in rows),strict=True)]
    assert len(fields)==4
    trials=[]
    for chosen in combinations(range(4),3):
        fits=[interp(gains,z,chosen)for z in fields]
        def values(g):
            opened=[sqrt(fits[0](g))+START]
            fixed=[]
            for curve in fits[1:]:
                force=curve(g)
                opened.append(sqrt(memory*opened[-1]**2+force))
                fixed.append(sqrt(force/(1-memory)))
            return opened,fixed
        error=0.
        for g,ref in zip(gains,rows,strict=True):
            direct,fixed=values(g)
            error=max(error,max(abs(q-r)for q,r in zip(direct+fixed,ref['openings_A']+ref['fixed_A'],strict=True)))
        assert error<5.e-10
        def threshold(kind):
            def highest(g):
                direct,fixed=values(g)
                if kind=='three':return max(direct[:3])
                if kind=='end':return max(direct)
                assert kind=='copy'
                return max(direct[0],*fixed)
            lo,hi=-.1,.1
            assert highest(lo)<OPEN<=highest(hi)
            for _ in range(55):
                g=(lo+hi)/2
                if highest(g)<OPEN:lo=g
                else:hi=g
            assert abs(highest(hi)-OPEN)<1.e-12
            return hi
        trials.append(dict(three=threshold('three'),end=threshold('end'),copy=threshold('copy'),
                           check_A=error))
    # Preserve the lowest equality over all four leave-one-out checks.
    results={k:min(q[k]for q in trials)for k in ('three','end','copy')}
    spread=max(max(q[k]for q in trials)-results[k]for k in results)
    assert spread<1.e-8 and results['copy']<=results['end']<=results['three']
    return dict(**results,repeat_spread=spread,check_A=max(q['check_A']for q in trials),
                phase=rows[0]['phase'],half=rows[0]['half'])

def comparison(history,period):
    assert set(history)==set(LABELS)
    gains=[history[q]['gain']for q in LABELS]
    assert len(set(gains))==4 and max(gains)==gains[0]==.02
    paths=[]
    for ch in zip(*(history[k]['histories']for k in LABELS),strict=True):
        assert len({(r['phase'],r['half'])for r in ch})==1
        paths.append(trace(gains,ch,exp(-period)))
    assert len({(r['phase'],r['half'])for r in paths})==4
    bound={k:min(r[k]for r in paths)for k in ('three','end','copy')}
    for k,g in zip(LABELS,gains,strict=True):
        item=history[k]
        for field,limit in (('three',max(item['openings_A'][:3])),('end',item['direct']['open_A']),
                            ('copy',item['replay']['open_A'])):
            assert (g>=bound[field])==(limit>=OPEN)
    # For g > .02, scaling the entire starting and sample current by the
    # gain ratio overstates the additive offset and opening allowance.
    ratio=max(1.,(1+bound['copy'])/1.02)
    larger=history['CB349']['replay']
    return dict(**bound,paths=paths,replay_versus_two_percent=bound['copy']-.02,
        slow_upper_A=ratio*larger['slow_A'],fast_upper_A=ratio*larger['fast_A'],
        comparison_gain=max(.02,bound['copy']))

def run(preview):
    summaries={}
    inputs={q.name:digest(q)for q in (Path(__file__),HERE/'observe.py',HERE/'train_math.py')}
    for label,(ref,period) in TESTS.items():
        if preview and not (HERE/ref).exists():continue
        doc=read(HERE/ref)
        assert all(doc[k]is v for k,v in HOLD.items())
        inputs[ref]=digest(HERE/ref)
        cases={'original':doc['options']}if 'options'in doc else doc['indicators']
        results={}
        for title,records in cases.items():
            x=comparison(records,period)
            print('gain_room.py',label,title,*[round(x[k]*100,6)for k in ('three','end','copy')])
            results[title]=x
        summaries[label]=results
    return dict(**HOLD,opening_A=OPEN,spread_A=START,tests=summaries,sources=inputs)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    preview='--preview'in sys.argv
    report=run(preview)
    if preview:sys.exit(0)
    if FILE.exists()or '--check'in sys.argv:assert read(FILE)==report
    else:
        FILE.write_text(json.dumps(report,indent=1,ensure_ascii=False,allow_nan=False)+'\n')
        assert read(FILE)==report
