"""Prove recorded bounds on generated winding channels. Never synthesize physical test entries."""
from pathlib import Path
from hashlib import sha256
from copy import deepcopy
from tempfile import TemporaryDirectory
from itertools import product
import io
import csv
import json
import sys
import numpy as np
import winding_record as io_adc
from winding_record import winding as f

ROOT=Path(__file__).resolve().parents[1]
E=ROOT/'evidence'
S=ROOT.parent/'simulation'


def config(hz,peak):
    return dict(source='Synthetic sine only',calibration='Model control',phase_basis='Signed synthetic phase input',
        state_basis='Assumed starting RMS at half the peak',clock_synchronized=True,capture_intact=True,adc='ADS131M04',
        input_gain=4,oversampling_ratio=128,sample_Hz=32000,shunt_ohm=.1,line_Hz=hz,full_scale_V=.3,
        gain_fraction=.02,offset_V=.0001,skew_us=250.,phase_error_V=.001,phase_limit_V=.3,
        initial_A=[[peak/2-.0005,peak/2+.0005] for _ in range(2)])


def sine(hz,peak):
    t=np.arange(f.RATE//5+2*f.SKEW)/f.RATE
    y=np.sin(2*np.pi*hz*t+.13)
    return peak*abs(y),.14*y


def exported(codes,ref):
    out=io.StringIO()
    w=csv.writer(out)
    w.writerow(io_adc.HEAD)
    w.writerows(zip(range(len(ref)),codes,ref,strict=True))
    return out.getvalue()


def reference(a,n,seed):
    # Direct sums on one cycle and a separate held-value exponential recursion.
    m=max(np.convolve(a*a,np.ones(n)/n,mode='valid'))**.5
    z=seed**2
    alpha=np.exp(-1/f.RATE)
    peak=0.
    for val in a:
        z=z*alpha+(1-alpha)*val**2
        peak=max(z,peak)
    return m,peak**.5


def check(hz,peak):
    wave,ref=sine(hz,peak)
    meta=config(hz,peak)
    n=round(f.RATE/hz)
    raw=np.rint(wave*.100/f.LSB).astype(np.int64)
    csv_text=exported(raw,ref)
    report=io_adc.parse(io.StringIO(csv_text),meta)
    with TemporaryDirectory() as td:
        a=Path(td)/'sample.csv'
        b=Path(td)/'data.json'
        a.write_bytes(csv_text.encode())
        b.write_text(json.dumps(meta))
        back=io_adc.read(a,b)
        assert back['csv_sha256']==sha256(csv_text.encode()).hexdigest()
        assert all(back[k]==v for k,v in report.items())
    offered=[]
    for lag in range(-8,9):
        mask=np.roll(ref,lag)[8:-8]>=0
        a=wave[8:-8]
        records=[reference(a*z,n,peak/2) for z in (mask,~mask)]
        offered.append(np.maximum(*records))
    actual=np.array(offered)
    for col,name in enumerate(('fast','slow')):
        lo,hi=report[name]['peak_range_A']
        assert lo<=min(actual[:,col])+1.e-10 and hi>=max(actual[:,col])-1.e-10
    # Probe the gain and offset extremes with positive and inverted current signals.
    for gain,offset,sign in product([-.02,.02],[-.0001,.0001],[-1,1]):
        c=np.rint((sign*wave*.1*(1+gain)+offset)/f.LSB).astype(np.int64)
        low,high=f.inputs(c)
        assert max(low-wave)<1.e-11 and min(high-wave)>-1.e-11
    assert report['slow']['comparison']==('below' if peak<.5 else 'unresolved' if peak==.546 else 'reached')
    return dict(line_Hz=hz,synthetic_peak_A=peak,output=report,phase_cases=len(offered),gain_controls=8*len(raw))


def invalid():
    meta=config(50,.55)
    badcases={'gain_fraction':.021,'skew_us':251,'offset_V':0.,'input_gain':8,'initial_A':[[.1,.2],[-1,.3]],
         'line_Hz':59,'adc':'other','clock_synchronized':False,'capture_intact':1,'source':'','oversampling_ratio':64,
         'phase_error_V':float('nan'),'sample_Hz':16000,'full_scale_V':.32,'state_basis':'unknown','shunt_ohm':.11}
    trials=[]
    for k in meta:
        x=deepcopy(meta)
        del x[k]
        trials.append(x)
    trials.extend([{**meta,k:v} for k,v in badcases.items()])
    for x in trials:
        try:io_adc.require(x)
        except ValueError:continue
        raise AssertionError(x)
    a,ref=sine(50,.55)
    good=exported(np.rint(a*.1/f.LSB).astype(int),ref)
    lines=good.splitlines()
    cases=[lines[1:],lines[:100],lines[:10]+lines[11:],lines[:2]+lines[1:],lines[:1]+['0,8388607,.1']+lines[2:],
          lines[:1]+['0,-8388608,.1']+lines[2:],lines[:1]+['0,1,.3']+lines[2:],lines[:1]+['0,1,nan']+lines[2:],
          exported(np.ones(len(ref),dtype=int),np.ones_like(ref)*.1).splitlines()]
    for events in cases:
        try:io_adc.parse(events,meta)
        except ValueError:continue
        raise AssertionError(events[:3])
    try:json.loads('{"sample_Hz":1,"sample_Hz":2}',object_pairs_hook=io_adc.distinct)
    except ValueError:pass
    else:raise AssertionError('Duplicate keys accepted')
    return len(cases)+len(trials)+1


def build():
    cal=S/'winding-calibration.json'
    prior=S/'winding-sensor-margin.json'
    c=json.loads(cal.read_text())
    z=json.loads(prior.read_text())
    assert z['adc']=='ADS131M04' and z['input_gain']==4 and z['output_rate_Hz']==f.RATE
    assert z['oversampling_ratio']==128 and z['shunt_ohm']==f.SHUNT and z['fast_limit_A']==f.FAST
    assert c['gain_target']==f.GAIN and c['offset_target_V']==f.OFFSET and c['selected']['threshold_A']==f.SLOW
    assert z['thermal_limit_A']!=f.SLOW
    rows=[check(h,p) for h,p in product((50,60),(.38,.546,.55,.98))]
    assert rows[3]['output']['fast']['comparison']==rows[-1]['output']['fast']['comparison']=='reached'
    files=[Path(__file__),Path(f.__file__),Path(io_adc.__file__),cal,prior]
    return dict(physical_records=0,synthetic=True,release=False,rows=rows,negative_controls=invalid(),
        calibration_checks=sum(r['gain_controls'] for r in rows),phase_cases=sum(r['phase_cases'] for r in rows),
        hashes={v.name:sha256(v.read_bytes()).hexdigest() for v in files})


if __name__=='__main__':
    assert sys.argv[1:] in (['--write'],['--check'])
    result=build()
    for name,row in [('winding-tests.json',result),('winding-example.json',config(50,.546))]:
        p=E/name
        raw=json.dumps(row,allow_nan=False,indent=1)+'\n'
        if sys.argv[1]=='--write':p.write_text(raw)
        assert p.read_text()==raw
    print(result['calibration_checks'],result['phase_cases'],result['negative_controls'])
    print(result['rows'][1]['output'])
