"""Read the solved winding records. Export a fixed comparison with no connection to equipment."""
from hashlib import sha256
from pathlib import Path
import sys
import json

HERE=Path(__file__).resolve().parent
E=HERE.parent/'evidence'
OUTPUT=E/'winding-display.js'
TRACE=('Rt','Ra','Rb')
FAVORED=((220,512),(242,256),(132,256))
READINGS=('open_A','before_second_A','slow_first_A','slow_second_A','fast_peak_A')
INTERVALS=('overload_1','recovery_1','overload_2','recovery_2','repeated')


def shape(d):
    assert d['history_start_s']==.3 and d['history_increment_s']==.001
    histories=d['detector']['slow_history_A']
    def milli(a):
        assert len(a)==801 and min(a)>0 and max(a)<.4
        return [round(v*1.e3,6) for v in a]
    y={k:milli(d['arms'][k]['history_A']) for k in TRACE}
    for key in ('high','nominal','low'):
        y[key]=[max(a,b) for a,b in zip(*(milli(histories[f'{key}_{h}'])for h in (0,1)),strict=True)]
    mechanical=d['intervals']
    records=[]
    for label in INTERVALS:
        interval=mechanical[label]
        seg=interval['segments']
        assert abs(sum(seg[k]['W']for k in TRACE)-interval['HV_W'])<1.e-9
        for k in TRACE:
            assert abs(seg[k]['rms_A']**2*d['ohms'][k]-seg[k]['W'])<1.e-9
        records.append([interval['HV_W'],interval['HV_J'],interval['CT_minus_HV_W'],
                        interval['specified_copper_W'],seg['Rctsense']['W']])
    assert abs(sum(q[1] for q in records[:4])-records[4][1])<1.e-8
    hi=d['detector']['stats']['high_slow']
    hits=[q['slow']['crossed_s'] for q in d['detector']['rows'] if q['corner']=='high'and q['slow']['crossed_s']is not None]
    assert len(hits)==hi['hits'] and len(d['detector']['rows'])==48
    return dict(arms=y,physical=max(d['arms'][k]['slow']['peak_A']for k in TRACE),
             slow=hi['second_A'],first=hi['first_A'],fast=max(d['detector']['stats']['high_fast'][k]
                       for k in ('first_A','second_A')),earliest=min(hits)if hits else None,loss=records)


def build():
    inputs={}
    def read(file):
        b=file.read_bytes()
        inputs[file.name]=sha256(b).hexdigest()
        d=json.loads(b)
        assert not d['release'] and not d['hardware_verified']
        return d
    series=[]
    for v,limit in FAVORED:
        n=limit if (E/f'winding-energy-{v}-{limit}.json').is_file()else 128
        p=E/f'winding-energy-{v}-{n}.json'
        result=read(p)
        assert (result['line'],result['steps'])==(v,n)
        series.append(dict(volts=v,hz=result['line_hz'],steps=n,file=p.name,**shape(result)))
    window=read(E/'shunt-window.json')
    limits=[window['limits_A'][k] for k in READINGS]
    assert limits==[.264,.264,.275,.275,.45]
    assert len(window['runs'])==8
    options=[]
    for part in window['options']:
        key=part['label']
        groups=[]
        for r in window['runs']:
            record=r['comparison'][key]
            bounds=[[record['bounds'][k][x] for x in ('lower_A','upper_A')]for k in READINGS]
            assert all(a<=b for a,b in bounds)
            assert set(record['hold'])=={k for k,(_,b),lim in zip(READINGS,bounds,limits,strict=True)if b>=lim}
            assert set(record['lower_reaches'])=={k for k,(a,_),lim in zip(READINGS,bounds,limits,strict=True)if a>=lim}
            groups.append(dict(volts=r['line_V'],period=r['period_ms'],steps=r['steps'],bounds=bounds))
        options.append(dict(key=key,part=part['part'],gain=part['gain'],groups=groups))
    inputs['display.py']=sha256(Path(__file__).read_bytes()).hexdigest()
    payload=dict(limits=limits,series=series,options=options,inputs=inputs,release=False,
                 operation_authorized=False,hardware_verified=False)
    return 'window.windingDisplay='+json.dumps(payload,allow_nan=False,separators=(',',':'))+';\n'


if __name__=='__main__':
    text=build()
    if '--check'in sys.argv:assert OUTPUT.read_text()==text
    else:OUTPUT.write_text(text)
    print('display.py',len(text),sha256(text.encode()).hexdigest())
