"""Prove detector memory and marker integrity on two synthetic continuous files."""
import io
import json
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import numpy as np
import test_winding as base
import winding_events as segments
from winding_events import w,reader


def signature(data):
    return sha256(data).hexdigest()


def make(hz):
    q=w.RATE//10
    n=22*q+2*w.SKEW
    amp=np.full(n,.510)
    events=[]
    for j in range(5):
        i=w.SKEW+(2+4*j)*q
        amp[i:i+q]=.720
        events.append([i,i+q])
    phi=np.sin(.13+2.*np.pi*hz*np.arange(n)/w.RATE)
    current=abs(phi)*amp
    ref=.14*phi
    data=base.exported(np.rint(current*w.SHUNT/w.LSB).astype(int),ref).encode()
    metadata=base.config(hz,.510)
    markers=dict(csv_sha256=signature(data),basis='Synthetic array indices only',events=events)
    return current,ref,data,metadata,markers


def independent(current,ref,output,n):
    """Sum the analytic exponential weights instead of calling the detector recurrence."""
    y=current[w.SKEW:-w.SKEW]**2
    time=np.arange(1,len(y)+1)/w.RATE
    weights=np.exp(time)
    drop=-np.expm1(-1./w.RATE)
    comparisons=0
    for lag in range(-w.SKEW,w.SKEW+1):
        sign=np.roll(ref,lag)[w.SKEW:-w.SKEW]>=0
        fast=[]
        slow=[]
        for pick in (sign,~sign):
            seq=y*pick
            e=np.r_[0.,np.cumsum(seq)]
            fast.append(np.sqrt(np.maximum(0.,e[n:]-e[:-n])/n))
            slow.append(np.sqrt((.255**2+drop*np.cumsum(seq*weights))/weights))
        for name,data,start in [('fast',fast,w.SKEW+n-1),('slow',slow,w.SKEW)]:
            envelope=np.maximum(*data)
            for record in output['segments']:
                a=record['first']-start
                b=record['stop']-start
                v=float(np.max(envelope[a:b]))
                lo,hi=record[name]['peak_range_A']
                assert lo-1.e-9<=v<=hi+1.e-9
                comparisons+=1
    return comparisons


def run(hz):
    current,ref,csv,meta,marks=make(hz)
    with TemporaryDirectory() as temp:
        files=[Path(temp)/x for x in ('samples.csv','meta.json','markers.json')]
        files[0].write_bytes(csv)
        files[1].write_text(json.dumps(meta))
        files[2].write_text(json.dumps(marks))
        saved=reader.read(*files[:2])
        out=segments.read(*files)
        assert all(saved[k]==v for k,v in out['summary'].items())
        assert out['events_sha256']==signature(files[2].read_bytes())
        assert out['csv_sha256']==marks['csv_sha256']
        first=out['segments'][0]
        last=out['segments'][-1]
        assert first['first']==w.SKEW+round(w.RATE/hz)-1 and last['stop']==len(current)-w.SKEW
        for a,b in zip(out['segments'],out['segments'][1:]):
            assert a['stop']==b['first']
            for leg in ('positive','negative'):
                assert a['halves'][leg]['last_A']==b['halves'][leg]['prior_A']
        files[2].write_bytes(b'{"basis":"A","basis":"B"}')
        try:segments.read(*files)
        except ValueError as e:assert 'Repeated' in str(e)
        else:raise AssertionError('Duplicate event field')
    events=[q for q in out['segments'] if q['stage']=='event']
    assert len(events)==5 and events[0]['slow']['comparison']=='below'
    assert events[-1]['slow']['comparison']=='reached'
    count=independent(current,ref,out,round(w.RATE/hz))
    return dict(hz=hz,events=marks,checks=count,report=out)


def invalid():
    first=650
    stop=70408
    pairs=[[6408,9608],[19208,22408]]
    digest='b'*64
    spec=dict(events=pairs,basis='synthetic',csv_sha256=digest)
    errors=[[],[pairs[0]],None,pairs[::-1],[[650,660],pairs[1]],[[651,660],[660,690]],
        [[6408,6408],pairs[1]],[[6200.5,6300],pairs[1]],[pairs[0],[19208,stop]],
        [[6200,True],pairs[1]],[[6408,12002],[10001,15000]],[[6408],pairs[1]],[[6408,7200,1],pairs[1]]]
    trials=[dict(spec,events=e) for e in errors]
    trials.extend([dict(spec,extra=1),dict(spec,basis='pending'),dict(spec,csv_sha256='c'*64),{},None])
    for x in trials:
        try:segments.segments(x,digest,first,stop)
        except ValueError:continue
        raise AssertionError(x)
    for value in ('1_2','0.1',' +5','1e3'):
        try:reader.channels([','.join(reader.HEAD),'0,'+value+',.02'],base.config(50,.51))
        except ValueError as e:assert 'signed decimal' in str(e)
        else:raise AssertionError(value)
    return len(trials)+4+2


def build():
    runs=[run(h) for h in (50,60)]
    files=[Path(k.__file__) for k in (segments,reader,base,w)]+[Path(__file__),base.E/'winding-tests.json']
    return dict(physical_records=0,synthetic=True,release=False,tests=runs,invalid=invalid(),
         comparisons=sum(q['checks'] for q in runs),hashes={k.name:signature(k.read_bytes()) for k in files})


if __name__=='__main__':
    assert sys.argv[1:] in (['--check'],['--write'])
    out=build()
    f=base.E/'winding-events.json'
    raw=json.dumps(out,indent=1,allow_nan=False)+'\n'
    if sys.argv[1]=='--write':f.write_text(raw)
    assert f.read_text()==raw
    print(out['comparisons'],out['invalid'])
    for q in out['tests']:
        print(q['hz'],[(r['slow']['peak_range_A'],r['slow']['comparison']) for r in q['report']['segments'] if r['stage']=='event'])
